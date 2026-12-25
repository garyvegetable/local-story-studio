#!/usr/bin/env python3
"""100% Offline, Commercial-Safe (Apache-2.0 / MIT) Chinese & Multilingual TTS + Word Alignment.
Drop-in replacement for edge-tts-narrate.mjs using Apple Silicon MLX:
  - TTS:     mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit (Apache-2.0)
  - Aligner: mlx-community/Qwen3-ForcedAligner-0.6B-8bit       (Apache-2.0)

Emits the exact same contract as edge-tts-narrate.mjs:
  narration.wav (48kHz mono PCM), words.json, captions.json, timings.json, rms.json
"""
import argparse
import gc
import json
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

import mlx.core as mx
import numpy as np

TTS_MODEL = "mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit"
ALIGN_MODEL = "mlx-community/Qwen3-ForcedAligner-0.6B-8bit"


def clean_key(s: str) -> str:
    return "".join(re.findall(r"[\w]+", s, flags=re.UNICODE)).replace("_", "").lower()


def write_wav_mono_f32(path: Path, samples: np.ndarray, sr: int) -> None:
    pcm = np.clip(samples, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())


def extract_rms(wav_path: Path, out_path: Path, fps: int = 30) -> None:
    with wave.open(str(wav_path), "rb") as w:
        sr = w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    hop = max(1, sr // fps)
    rms = [float(np.sqrt(np.mean(pcm[i : i + hop] ** 2))) for i in range(0, len(pcm), hop)]
    p95 = max(1e-6, float(np.percentile(rms, 95))) if rms else 1.0
    out_path.write_text(
        json.dumps({"fps": fps, "values": [round(min(1.0, r / p95), 4) for r in rms]}),
        encoding="utf-8",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script_json", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--model", default=TTS_MODEL, help="Override HF MLX TTS model (e.g. mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit)")
    ap.add_argument("--speaker", default=None, help="Override speaker (e.g. dylan, uncle_fu, vivian, serena)")
    ap.add_argument("--language", default="Chinese")
    ap.add_argument("--instruct", default=None, help="Emotion/style instruction")
    ap.add_argument("--gap-sec", type=float, default=0.26, help="Default silence gap between script lines")
    ap.add_argument("--trim-db", type=float, default=-54.0, help="Soft silence trim threshold in dB relative to line peak")
    ap.add_argument("--cps-min", type=float, default=None, help="Optional min chars/sec gate; retries with new seed if violated")
    ap.add_argument("--cps-max", type=float, default=None, help="Optional max chars/sec gate; retries with new seed if violated")
    ap.add_argument("--max-retries", type=int, default=4, help="Max auto-retry attempts per line when outside cps gate")
    ap.add_argument("--temperature", type=float, default=None, help="Optional sampling temperature")
    ap.add_argument("--top-p", type=float, default=None, help="Optional nucleus top_p")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    spec = json.loads(args.script_json.read_text(encoding="utf-8"))
    lines = spec.get("lines") or []
    if not lines:
        raise ValueError("script.json must contain a non-empty lines array")

    tts_model = args.model or spec.get("qwen_model") or TTS_MODEL
    speaker = args.speaker or spec.get("qwen_speaker") or "dylan"
    default_instruct = args.instruct if args.instruct is not None else spec.get(
        "qwen_instruct", "用自然温暖、像朋友聊天一样清晰流畅的科普解说语气说"
    )
    lead_sec = float(spec.get("leadSec", 0.25))
    tail_sec = float(spec.get("tailSec", 0.60))
    trim_thresh = 10.0 ** (args.trim_db / 20.0)

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / "tts_qwen3"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # --- 1) Synthesize speech offline with Qwen3-TTS (MLX) ---
    from mlx_audio.tts.utils import load_model as load_tts

    t0 = time.perf_counter()
    tts = load_tts(tts_model)
    tts_load_sec = time.perf_counter() - t0
    model_size = getattr(getattr(tts, "config", None), "tts_model_size", "unknown")
    instruct_supported = str(model_size) != "0b6"
    if not instruct_supported and default_instruct:
        print(
            f"Warning: model size '{model_size}' silently drops instruct in mlx_audio! "
            f"Use 1.7B-CustomVoice-8bit for real instruct control.",
            file=sys.stderr,
        )
    supported = []
    if hasattr(tts, "get_supported_speakers"):
        supported = list(tts.get_supported_speakers() or [])
    if supported:
        lut = {s.lower(): s for s in supported}
        if speaker.lower() in lut:
            speaker = lut[speaker.lower()]
        else:
            print(f"Warning: speaker '{speaker}' not in {supported}; falling back to '{supported[0]}'", file=sys.stderr)
            speaker = supported[0]

    sr = None
    chunks = []
    line_ranges = []  # (line_idx, start_sample, end_sample, line_gap)
    line_meta = []
    cursor_samples = 0

    t1 = time.perf_counter()
    for i, line in enumerate(lines):
        text = str(line["text"]).strip()
        line_instruct = str(line.get("instruct", default_instruct)) if default_instruct is not None or "instruct" in line else None
        base_seed = int(line.get("seed", args.seed + i * 17))
        line_gap = float(line.get("gapSec", args.gap_sec))
        cps_lo = line.get("cpsMin", args.cps_min)
        cps_hi = line.get("cpsMax", args.cps_max)
        nchars = len(clean_key(text))

        best = None  # (dist_to_target, seg, sr_val, used_seed, cps, dur, attempts)
        attempts_allowed = 1 + (args.max_retries if (cps_lo is not None or cps_hi is not None) else 0)
        lo_v = float(cps_lo) if cps_lo is not None else 0.0
        hi_v = float(cps_hi) if cps_hi is not None else 99.0
        target_mid = (lo_v + hi_v) / 2.0 if (cps_lo is not None and cps_hi is not None) else 3.2

        for att in range(attempts_allowed):
            line_seed = base_seed + att * 997
            # Per-line deterministic seed so editing 1 line never scrambles sibling lines!
            mx.random.seed(line_seed)
            gen_kwargs = {
                "text": text,
                "speaker": speaker,
                "language": args.language,
                "instruct": line_instruct,
                "verbose": False,
            }
            if args.temperature is not None:
                gen_kwargs["temperature"] = args.temperature
            if args.top_p is not None:
                gen_kwargs["top_p"] = args.top_p
            audio_parts = []
            cur_sr = sr
            for res in tts.generate_custom_voice(**gen_kwargs):
                arr = np.asarray(res.audio, dtype=np.float32).reshape(-1)
                audio_parts.append(arr)
                if cur_sr is None:
                    cur_sr = int(res.sample_rate)
            cand = np.concatenate(audio_parts) if audio_parts else np.zeros(int((cur_sr or 24000) * 0.2), dtype=np.float32)

            # Gentle bedtime-safe trim (-54 dB default) preserving soft breath tails + smooth micro-fades
            peak = max(1e-6, float(np.max(np.abs(cand))))
            idx = np.where(np.abs(cand) > peak * trim_thresh)[0]
            if len(idx):
                pad_head = int(cur_sr * 0.05)
                pad_tail = int(cur_sr * 0.14)
                cand = cand[max(0, idx[0] - pad_head) : min(len(cand), idx[-1] + pad_tail)].copy()
            fade_in = min(int(cur_sr * 0.03), len(cand) // 4)
            fade_out = min(int(cur_sr * 0.08), len(cand) // 3)
            if fade_in > 1:
                cand[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
            if fade_out > 1:
                cand[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

            dur_c = len(cand) / max(1, cur_sr)
            cps_c = nchars / max(0.1, dur_c)
            in_band = (lo_v <= cps_c <= hi_v)
            dist = abs(cps_c - target_mid)
            if best is None or (in_band and not best[6]) or (in_band == best[6] and dist < best[0]):
                best = (dist, cand, cur_sr, line_seed, cps_c, dur_c, in_band, att + 1)
            if in_band:
                break

        _, seg, sr, line_seed, _, seg_dur, _, used_att = best
        if i == 0:
            lead = np.zeros(int(sr * lead_sec), dtype=np.float32)
            chunks.append(lead)
            cursor_samples += len(lead)
        else:
            prev_gap = line_ranges[-1][3]
            gap = np.zeros(int(sr * prev_gap), dtype=np.float32)
            chunks.append(gap)
            cursor_samples += len(gap)

        # Simple line-level acoustic QC stats (RMS dB & coarse voiced F0 via autocorrelation)
        rms_val = float(np.sqrt(np.mean(seg ** 2))) + 1e-9
        rms_db = 20.0 * np.log10(rms_val)
        f0_samples = []
        win = int(sr * 0.04)
        hop = int(sr * 0.02)
        lo_lag, hi_lag = max(1, int(sr / 420.0)), int(sr / 110.0)
        for st in range(0, max(0, len(seg) - win), hop):
            fr = seg[st : st + win]
            if float(np.sqrt(np.mean(fr ** 2))) < rms_val * 0.7:
                continue
            fr = fr - np.mean(fr)
            ac = np.correlate(fr, fr, mode="full")[win - 1 :]
            if ac[0] <= 1e-9 or hi_lag >= len(ac):
                continue
            sub = ac[lo_lag:hi_lag]
            pk = int(np.argmax(sub)) + lo_lag
            if ac[pk] / ac[0] > 0.45:
                f0_samples.append(sr / pk)
        med_f0 = float(np.median(f0_samples)) if f0_samples else 0.0
        line_meta.append({
            "line": i,
            "seed": line_seed,
            "attempts": used_att,
            "gapAfterSec": round(line_gap, 3),
            "chars": nchars,
            "durSec": round(seg_dur, 3),
            "charsPerSec": round(nchars / max(0.1, seg_dur), 2),
            "rmsDb": round(rms_db, 2),
            "medianF0Hz": round(med_f0, 1),
        })

        s0 = cursor_samples
        chunks.append(seg)
        cursor_samples += len(seg)
        line_ranges.append((i, s0, cursor_samples, line_gap))

    tail = np.zeros(int(sr * tail_sec), dtype=np.float32)
    chunks.append(tail)
    full_audio = np.concatenate(chunks)
    tts_gen_sec = time.perf_counter() - t1

    raw_wav = tmp_dir / "qwen3_raw.wav"
    write_wav_mono_f32(raw_wav, full_audio, sr)

    # Free TTS memory cleanly before loading aligner (keeps peak unified RAM low on 16GB M5)
    del tts
    gc.collect()
    mx.clear_cache()

    # Resample to 48kHz mono PCM for exact pipeline parity
    narration_wav = out_dir / "narration.wav"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(raw_wav), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(narration_wav)],
        check=True,
    )
    duration = len(full_audio) / sr

    # --- 2) Align words/characters offline with Qwen3-ForcedAligner (MLX) ---
    from mlx_audio.stt.utils import load_model as load_stt

    t2 = time.perf_counter()
    aligner = load_stt(ALIGN_MODEL)
    align_load_sec = time.perf_counter() - t2

    t3 = time.perf_counter()
    words = []
    captions = []
    shots_map = {}
    for (i, s0, s1, line_gap) in line_ranges:
        line = lines[i]
        text = str(line["text"]).strip()
        offset = s0 / sr
        line_end = s1 / sr
        line_wav = tmp_dir / f"line_{i:02d}.wav"
        write_wav_mono_f32(line_wav, full_audio[s0:s1], sr)

        res = aligner.generate(audio=str(line_wav), text=text, language=args.language)
        items = getattr(res, "items", None) or []
        for it in items:
            wt = str(it.text)
            ws = max(0.0, offset + float(it.start_time))
            we = min(duration, offset + float(it.end_time))
            if we < ws:
                we = ws
            ck = clean_key(wt)
            if not ck:
                continue
            words.append({"index": len(words), "word": wt, "clean": ck, "start": round(ws, 4), "end": round(we, 4)})

        c_start = round(offset, 3)
        c_end = round(line_end + min(0.24, line_gap * 0.45), 3)
        shot_id = int(line.get("shot", i + 1))
        captions.append({"start": c_start, "end": min(round(duration, 3), c_end), "text": str(line.get("caption") or text).strip(), "shot": shot_id})
        if shot_id not in shots_map:
            shots_map[shot_id] = [c_start, c_end]
        else:
            shots_map[shot_id][1] = c_end

    align_sec = time.perf_counter() - t3
    del aligner
    gc.collect()
    mx.clear_cache()

    # Build contiguous shot boundaries matching edge-tts-narrate.mjs contract
    ordered_shots = sorted(shots_map.items(), key=lambda kv: kv[0])
    shots = []
    for k, (sid, (st, en)) in enumerate(ordered_shots):
        s_start = 0.0 if k == 0 else round((ordered_shots[k - 1][1][1] + st) / 2, 3)
        s_end = duration if k + 1 == len(ordered_shots) else round((en + ordered_shots[k + 1][1][0]) / 2, 3)
        shots.append({"shot": sid, "start": s_start, "end": s_end})

    # Continuity stats between adjacent lines for objective bedtime QA
    rms_jumps = [round(abs(line_meta[k]["rmsDb"] - line_meta[k - 1]["rmsDb"]), 2) for k in range(1, len(line_meta))]
    f0_jumps = [
        round(abs(line_meta[k]["medianF0Hz"] - line_meta[k - 1]["medianF0Hz"]), 1)
        for k in range(1, len(line_meta))
        if line_meta[k]["medianF0Hz"] > 0 and line_meta[k - 1]["medianF0Hz"] > 0
    ]
    qc = {
        "modelSize": str(model_size),
        "instructSupported": instruct_supported,
        "charsPerSecMin": min(m["charsPerSec"] for m in line_meta),
        "charsPerSecMax": max(m["charsPerSec"] for m in line_meta),
        "charsPerSecAvg": round(sum(m["chars"] for m in line_meta) / max(0.1, sum(m["durSec"] for m in line_meta)), 2),
        "maxRmsJumpDb": max(rms_jumps) if rms_jumps else 0.0,
        "maxF0JumpHz": max(f0_jumps) if f0_jumps else 0.0,
        "lines": line_meta,
    }

    timings = {
        "engine": "qwen3-tts-mlx",
        "model": tts_model,
        "aligner": ALIGN_MODEL,
        "voice": speaker,
        "instruct": default_instruct if instruct_supported else None,
        "instructSupported": instruct_supported,
        "supported_speakers": supported,
        "leadSec": lead_sec,
        "tailSec": tail_sec,
        "duration": round(duration, 6),
        "words": words,
        "captions": captions,
        "shots": shots,
        "qc": qc,
    }
    (out_dir / "timings.json").write_text(json.dumps(timings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "words.json").write_text(json.dumps(words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "captions.json").write_text(
        json.dumps([{k: c[k] for k in ("start", "end", "text")} for c in captions], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    extract_rms(narration_wav, out_dir / "rms.json", fps=30)

    print(
        json.dumps(
            {
                "narrationWav": str(narration_wav),
                "model": tts_model,
                "instructSupported": instruct_supported,
                "speaker": speaker,
                "durationSec": round(duration, 3),
                "sampleRateSrc": sr,
                "wordCount": len(words),
                "captionCount": len(captions),
                "shotCount": len(shots),
                "qcSummary": {k: v for k, v in qc.items() if k != "lines"},
                "benchmark": {
                    "ttsLoadSec": round(tts_load_sec, 2),
                    "ttsGenSec": round(tts_gen_sec, 2),
                    "alignLoadSec": round(align_load_sec, 2),
                    "alignSec": round(align_sec, 2),
                    "ttsRTF": round(tts_gen_sec / max(1e-6, duration), 3),
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
