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
    ap.add_argument("--speaker", default=None, help="Override speaker (e.g. dylan, uncle_fu, vivian, serena)")
    ap.add_argument("--language", default="Chinese")
    ap.add_argument("--instruct", default=None, help="Emotion/style instruction")
    ap.add_argument("--gap-sec", type=float, default=0.26, help="Silence gap between script lines")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    spec = json.loads(args.script_json.read_text(encoding="utf-8"))
    lines = spec.get("lines") or []
    if not lines:
        raise ValueError("script.json must contain a non-empty lines array")

    speaker = args.speaker or spec.get("qwen_speaker") or "dylan"
    instruct = args.instruct if args.instruct is not None else spec.get(
        "qwen_instruct", "用自然温暖、像朋友聊天一样清晰流畅的科普解说语气说"
    )
    lead_sec = float(spec.get("leadSec", 0.25))
    tail_sec = float(spec.get("tailSec", 0.60))

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / "tts_qwen3"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # --- 1) Synthesize speech offline with Qwen3-TTS (MLX) ---
    from mlx_audio.tts.utils import load_model as load_tts

    t0 = time.perf_counter()
    tts = load_tts(TTS_MODEL)
    tts_load_sec = time.perf_counter() - t0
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

    mx.random.seed(args.seed)
    sr = None
    chunks = []
    line_ranges = []  # (line_idx, start_sample, end_sample)
    cursor_samples = 0

    t1 = time.perf_counter()
    for i, line in enumerate(lines):
        text = str(line["text"]).strip()
        audio_parts = []
        for res in tts.generate_custom_voice(
            text=text,
            speaker=speaker,
            language=args.language,
            instruct=instruct,
            verbose=False,
        ):
            arr = np.asarray(res.audio, dtype=np.float32).reshape(-1)
            audio_parts.append(arr)
            if sr is None:
                sr = int(res.sample_rate)
        seg = np.concatenate(audio_parts) if audio_parts else np.zeros(int((sr or 24000) * 0.2), dtype=np.float32)

        # Trim soft leading/trailing silence (< -42dB) gently
        peak = max(1e-6, float(np.max(np.abs(seg))))
        idx = np.where(np.abs(seg) > peak * 0.008)[0]
        if len(idx):
            pad = int(sr * 0.03)
            seg = seg[max(0, idx[0] - pad) : min(len(seg), idx[-1] + pad)]

        if i == 0:
            lead = np.zeros(int(sr * lead_sec), dtype=np.float32)
            chunks.append(lead)
            cursor_samples += len(lead)
        else:
            gap = np.zeros(int(sr * args.gap_sec), dtype=np.float32)
            chunks.append(gap)
            cursor_samples += len(gap)

        s0 = cursor_samples
        chunks.append(seg)
        cursor_samples += len(seg)
        line_ranges.append((i, s0, cursor_samples))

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
    for (i, s0, s1) in line_ranges:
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
        c_end = round(line_end + min(0.18, args.gap_sec * 0.45), 3)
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

    timings = {
        "engine": "qwen3-tts-mlx",
        "model": TTS_MODEL,
        "aligner": ALIGN_MODEL,
        "voice": speaker,
        "instruct": instruct,
        "supported_speakers": supported,
        "leadSec": lead_sec,
        "tailSec": tail_sec,
        "duration": round(duration, 6),
        "words": words,
        "captions": captions,
        "shots": shots,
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
                "speaker": speaker,
                "durationSec": round(duration, 3),
                "sampleRateSrc": sr,
                "wordCount": len(words),
                "captionCount": len(captions),
                "shotCount": len(shots),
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
