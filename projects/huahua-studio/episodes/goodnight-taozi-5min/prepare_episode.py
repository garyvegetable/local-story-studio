#!/usr/bin/env python3
"""Phase 4 Episode Builder: 《晚安，桃子妹妹和花花》 (5-minute pure HuaHua bedtime story).

Runs 100% sandboxed after `qwen3-tts-narrate.py` produces `tts_qwen3/` + `timings.json`:
  1. Applies the user-approved `cal_s1_t80` chain (`atempo=0.80` + warm blanket EQ) to all 27 lines
     with progressive bedtime pauses and zero-drift proportional word/caption timestamp remapping.
  2. Mixes `narration.wav` with acoustic CC-BY-4.0 piano (`Meditation Impromptu 01`, 10s acrossfade,
     gentle sidechain ducking), stereo phase-offset CC0 rain (`ylmir-rain`), and subtle page-flip/chime cues
     normalized to `-18.5 LUFS` (`mixed_5min.wav`) + copies `CREDITS.md`.
  3. Compiles the complete 12-shot multi-scene declarative storyboard `story.json` aligned to exact
     sentence timestamps across all 4 procedural watercolor themes, varied seeds, close-ups (`bg_zoom`),
     3/4 blink-turns, calm bedtime eye choreography, final 75s warm sleep-dimming, and captionless sleep finale!
"""
from __future__ import annotations

import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

EP_DIR = Path(__file__).resolve().parent
STUDIO_DIR = EP_DIR.parents[1]
REPO_ROOT = STUDIO_DIR.parents[1]
AUDIO_REF = REPO_ROOT / "projects" / "star-postman-5min" / "audio"
AUDIO_LIB = REPO_ROOT / "assets" / "b-audio-library"

FILTER = "atempo=0.80,equalizer=f=220:t=q:w=1.2:g=1.5,equalizer=f=3600:t=q:w=1.0:g=-2.5"
SR = 48000


def gap_for_shot(shot_id: int, is_refrain: bool, is_last: bool) -> float:
    if is_last:
        return 0.0
    if shot_id <= 2:
        return 1.30 if is_refrain else 0.95
    if shot_id <= 4:
        return 1.50 if is_refrain else 1.05
    if shot_id == 5:
        return 1.25
    if shot_id == 6:
        return 1.45
    return 2.15 if is_refrain else 1.85


def apply_t80_and_remap() -> dict:
    tts_dir = EP_DIR / "tts_qwen3"
    out_dir = EP_DIR / "tts_t80"
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_backup = EP_DIR / "timings_raw.json"
    if not raw_backup.exists():
        shutil.copy2(EP_DIR / "timings.json", raw_backup)
    timings_old = json.loads(raw_backup.read_text(encoding="utf-8"))
    spec = json.loads((EP_DIR / "script.json").read_text(encoding="utf-8"))

    old_captions = timings_old["captions"]
    old_words = timings_old["words"]
    old_qc_lines = timings_old["qc"]["lines"]

    lead_sec = 1.4
    tail_sec = 8.5

    chunks = [np.zeros(int(SR * lead_sec), dtype=np.float32)]
    cursor = len(chunks[0])
    new_captions = []
    new_words = []
    shots_map = {}
    line_qc = []

    for i, oc in enumerate(old_captions):
        src_wav = tts_dir / f"line_{i:02d}.wav"
        dst_wav = out_dir / f"line_{i:02d}.wav"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y", "-i", str(src_wav),
                "-af", FILTER, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le",
                str(dst_wav),
            ],
            check=True,
        )
        with wave.open(str(dst_wav), "rb") as w:
            seg = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        new_dur = len(seg) / SR
        old_start = float(oc["start"])
        old_dur = float(old_qc_lines[i]["durSec"])
        old_end_speech = old_start + old_dur
        scale = new_dur / max(1e-6, old_dur)

        s0 = cursor / SR
        s1 = (cursor + len(seg)) / SR
        chunks.append(seg)
        cursor += len(seg)

        shot_id = int(oc["shot"])
        text = str(oc["text"])
        is_refrain = "呼——" in text
        is_last = i == len(old_captions) - 1
        no_caption = bool(spec["lines"][i].get("noCaption", False))
        gap = gap_for_shot(shot_id, is_refrain, is_last)
        if gap > 0:
            g = np.zeros(int(SR * gap), dtype=np.float32)
            chunks.append(g)
            cursor += len(g)

        for ow in old_words:
            if ow["start"] >= old_start - 0.02 and ow["start"] < old_end_speech + 0.05:
                ws = s0 + max(0.0, (ow["start"] - old_start)) * scale
                we = s0 + max(0.0, (ow["end"] - old_start)) * scale
                new_words.append({
                    "index": len(new_words),
                    "word": ow["word"],
                    "clean": ow["clean"],
                    "start": round(min(s1, ws), 4),
                    "end": round(min(s1, max(ws, we)), 4),
                })

        c_start = round(s0, 3)
        c_end = round(s1 + min(0.28, gap * 0.40), 3)
        cap_obj = {"start": c_start, "end": c_end, "text": text, "shot": shot_id}
        if no_caption:
            cap_obj["noCaption"] = True
        new_captions.append(cap_obj)
        if shot_id not in shots_map:
            shots_map[shot_id] = [c_start, c_end]
        else:
            shots_map[shot_id][1] = c_end

        nchars = int(old_qc_lines[i]["chars"])
        line_qc.append({
            "line": i,
            "durSec": round(new_dur, 3),
            "chars": nchars,
            "grossCps": round(nchars / max(0.1, new_dur), 2),
            "gapAfterSec": gap,
        })

    chunks.append(np.zeros(int(SR * tail_sec), dtype=np.float32))
    full = np.concatenate(chunks)
    duration = len(full) / SR

    narration_wav = EP_DIR / "narration.wav"
    with wave.open(str(narration_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((np.clip(full, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes())

    ordered = sorted(shots_map.items(), key=lambda kv: kv[0])
    shots = []
    for k, (sid, (st, en)) in enumerate(ordered):
        ss = 0.0 if k == 0 else round((ordered[k - 1][1][1] + st) / 2, 3)
        se = round(duration, 6) if k + 1 == len(ordered) else round((en + ordered[k + 1][1][0]) / 2, 3)
        shots.append({"shot": sid, "start": ss, "end": se})

    new_timings = dict(timings_old)
    new_timings["tempoFilter"] = FILTER
    new_timings["duration"] = round(duration, 6)
    new_timings["leadSec"] = lead_sec
    new_timings["tailSec"] = tail_sec
    new_timings["words"] = new_words
    new_timings["captions"] = new_captions
    new_timings["shots"] = shots
    new_timings["qc"] = {
        "tempo": 0.80,
        "grossCpsMin": min(m["grossCps"] for m in line_qc),
        "grossCpsMax": max(m["grossCps"] for m in line_qc),
        "grossCpsAvg": round(sum(m["chars"] for m in line_qc) / max(0.1, sum(m["durSec"] for m in line_qc)), 2),
        "lines": line_qc,
    }
    (EP_DIR / "timings.json").write_text(json.dumps(new_timings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (EP_DIR / "words.json").write_text(json.dumps(new_words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (EP_DIR / "captions.json").write_text(json.dumps(new_captions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return new_timings


def _find_audio_asset(rel_suffix: str) -> Path:
    matches = list(AUDIO_LIB.rglob(rel_suffix))
    if not matches:
        raise FileNotFoundError(f"Audio asset not found under {AUDIO_LIB}: {rel_suffix}")
    return matches[0]


def mix_lullaby_audio(timings: dict) -> str:
    duration = float(timings["duration"])
    shots = timings["shots"]
    voice_file = EP_DIR / "narration.wav"
    piano1 = AUDIO_REF / "meditation_impromptu_01.mp3"
    if not piano1.exists():
        raise FileNotFoundError(f"Missing acoustic piano lullaby track: {piano1}")

    # Copy CC-BY-4.0 attribution into episode folder
    if (AUDIO_REF / "CREDITS.md").exists():
        shutil.copy2(AUDIO_REF / "CREDITS.md", EP_DIR / "CREDITS.md")

    rain_l = _find_audio_asset("ylmir-rain/1.ogg")
    rain_r = _find_audio_asset("ylmir-rain/3.ogg")
    page_flip = _find_audio_asset("kenney-rpg/bookFlip1.ogg")
    soft_chime = _find_audio_asset("kenney-interface/confirmation_001.ogg")

    out_wav = EP_DIR / "mixed_5min.wav"
    fade_out_start = max(2.0, duration - 12.0)
    split_pt = 198.0
    xfade_dur = 10.0

    args = ["-y", "-v", "error"]
    filters = []
    idx = 0

    # 0) Warm silky bedtime vocal polish
    args += ["-i", str(voice_file)]
    filters.append(
        f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"highpass=f=85,lowpass=f=11000,acompressor=threshold=-32dB:ratio=2.4:attack=35:release=340:makeup=2.5,"
        f"apad=whole_dur={duration:.3f},asplit=2[v_main][v_sc]"
    )
    idx += 1

    # 1) Seamless 10s crossfade solo piano bed + gentle sidechain ducking
    args += ["-i", str(piano1)]
    p1 = idx; idx += 1
    args += ["-i", str(piano1)]
    p2 = idx; idx += 1
    filters.append(
        f"[{p1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"atrim=0:{split_pt + xfade_dur:.3f},asetpts=PTS-STARTPTS[p1]"
    )
    filters.append(
        f"[{p2}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"atrim=0:{max(20.0, duration - split_pt + xfade_dur):.3f},asetpts=PTS-STARTPTS[p2]"
    )
    filters.append(
        f"[p1][p2]acrossfade=d={xfade_dur}:c1=qsin:c2=qsin,atrim=0:{duration:.3f},"
        f"volume=0.22,afade=t=in:st=0:d=3.0,afade=t=out:st={fade_out_start:.3f}:d=11.0[bgm_raw]"
    )
    filters.append("[bgm_raw][v_sc]sidechaincompress=threshold=0.03:ratio=2.8:attack=120:release=850:makeup=1.0[bgm_duck]")

    # 2) Stereo phase-offset CC0 rain hush
    args += ["-stream_loop", "-1", "-i", str(rain_l)]
    rl = idx; idx += 1
    args += ["-stream_loop", "-1", "-i", str(rain_r)]
    rr = idx; idx += 1
    filters.append(
        f"[{rl}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,lowpass=f=3600[rain_l]"
    )
    filters.append(
        f"[{rr}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,lowpass=f=3600[rain_r]"
    )
    filters.append(
        f"[rain_l][rain_r]join=inputs=2:channel_layout=stereo,volume=0.042,"
        f"afade=t=in:st=0:d=4.5,afade=t=out:st={fade_out_start:.3f}:d=11.5[rain_bed]"
    )

    # 3) Subtle clothbound page turns + whisper-soft starlight chimes
    mix_labels = ["[v_main]", "[bgm_duck]", "[rain_bed]"]
    cues = []
    for s in shots:
        if 2 <= s["shot"] <= 6:
            cues.append((max(0.0, s["start"] - 0.3), page_flip, 0.085, 4500))
        if 2 <= s["shot"] <= 5:
            cues.append((s["start"] + (s["end"] - s["start"]) * 0.45, soft_chime, 0.052, 3800))

    for ci, (t_cue, fpath, gain, lp) in enumerate(cues):
        args += ["-i", str(fpath)]
        ms = round(t_cue * 1000)
        filters.append(
            f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"asetpts=PTS-STARTPTS,lowpass=f={lp},volume={gain},adelay={ms}|{ms}[sfx{ci}]"
        )
        mix_labels.append(f"[sfx{ci}]")
        idx += 1

    filters.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I=-18.5:TP=-2.0:LRA=8,aresample=48000[outa]"
    )
    args += ["-filter_complex", ";".join(filters), "-map", "[outa]", "-t", f"{duration:.3f}", "-c:a", "pcm_s16le", str(out_wav)]
    subprocess.run(["ffmpeg"] + args, check=True)

    rep = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(out_wav), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    return "\n".join(rep.stderr.strip().splitlines()[-12:])


def build_12_shot_storyboard(timings: dict) -> dict:
    """Compile a 12-shot narrative storyboard where EVERY shot directly illustrates its exact narration
    using procedural watercolor story friends (sleepy cloud, bunny, frog, pillow, moon boat, flying stars)
    and rule-of-thirds two-character interaction blocking!
    """
    caps = timings["captions"]
    total_dur = float(timings["duration"])

    def cut_after(line_idx: int) -> float:
        if line_idx >= len(caps) - 1:
            return round(total_dur, 3)
        return round(0.5 * (float(caps[line_idx]["end"]) + float(caps[line_idx + 1]["start"])), 3)

    cuts = [
        0.0,
        cut_after(1), cut_after(3), cut_after(6), cut_after(8),
        cut_after(11), cut_after(13), cut_after(16), cut_after(18),
        cut_after(21), cut_after(23), cut_after(24), round(total_dur, 3),
    ]

    def blink_beats(dur: float, end_sleepy: bool = False, end_happy: bool = False) -> list[dict]:
        beats = [{"t": 0.0, "eye": "open"}]
        if dur > 9.0:
            t1 = round(dur * 0.34, 2)
            beats += [{"t": t1, "eye": "happy"}, {"t": round(t1 + 0.16, 2), "eye": "open"}]
        if dur > 18.0:
            t2 = round(dur * 0.68, 2)
            beats += [{"t": t2, "eye": "happy"}, {"t": round(t2 + 0.16, 2), "eye": "open"}]
        if end_sleepy:
            beats.append({"t": round(max(2.0, dur * 0.56), 2), "eye": "sleepy"})
            beats.append({"t": round(max(3.5, dur * 0.84), 2), "eye": "happy"})
        elif end_happy:
            beats.append({"t": round(max(2.0, dur * 0.82), 2), "eye": "happy"})
        return beats

    # Each entry: (id, theme, seed, palette, mode, action, framing, head_turns_fn, eye_beats_fn, props_fn)
    raw_specs = [
        # S01: Bedtime bedroom — HuaHua beside Taozi's cozy wooden headboard, pillow & patchwork quilt; 4 lost stars in window
        ("S01", "cozy_bedroom", 42, None, "standing", "rest",
         {"size0": 755, "size1": 790, "cx0": 725, "cx1": 725, "foot_y": 922, "foot_frac": 0.935, "pan_x0": -20, "pan_x1": 16, "shadow": True},
         lambda d: [{"t": 0.0, "view": "front"}, {"t": round(d * 0.52, 2), "view": "34_L"}],
         lambda d: blink_beats(d, end_happy=True),
         lambda d: [
             {"kind": "bedside_pillow", "layer": "back", "x": 1520, "y": 815, "scale": 1.12, "bob_amp": 0.0},
             {"kind": "glowing_star", "layer": "front", "x": 295, "y": 310, "scale": 0.34, "phase": 0.0},
             {"kind": "glowing_star", "layer": "front", "x": 385, "y": 425, "scale": 0.30, "phase": 1.3},
             {"kind": "glowing_star", "layer": "front", "x": 515, "y": 325, "scale": 0.32, "phase": 2.4},
             {"kind": "glowing_star", "layer": "front", "x": 565, "y": 445, "scale": 0.28, "phase": 3.7},
         ]),

        # S02: HuaHua waves goodbye toward Taozi as 4 golden stars arc cleanly ABOVE & right of her for the mission!
        ("S02", "cozy_bedroom", 42, None, "standing", "wave_right_to_both",
         {"size0": 780, "size1": 825, "cx0": 735, "cx1": 735, "foot_y": 925, "foot_frac": 0.935, "pan_x0": 16, "pan_x1": -16, "shadow": True},
         lambda d: [{"t": 0.0, "view": "34_L"}, {"t": round(d * 0.45, 2), "view": "front"}],
         lambda d: blink_beats(d, end_happy=True),
         lambda d: [
             {"kind": "bedside_pillow", "layer": "back", "x": 1525, "y": 818, "scale": 1.12, "bob_amp": 0.0},
             {"kind": "glowing_star", "layer": "front", "x0": 410, "y0": 290, "x1": 1075, "y1": 345, "arc_y": 140, "move_start": 1.5, "move_end": d * 0.58, "scale": 0.56, "phase": 0.2},
             {"kind": "glowing_star", "layer": "front", "x0": 350, "y0": 330, "x1": 1195, "y1": 405, "arc_y": 150, "move_start": 2.8, "move_end": d * 0.66, "scale": 0.48, "phase": 1.4},
             {"kind": "glowing_star", "layer": "front", "x0": 480, "y0": 270, "x1": 1315, "y1": 475, "arc_y": 130, "move_start": 4.2, "move_end": d * 0.74, "scale": 0.44, "phase": 2.6},
             {"kind": "glowing_star", "layer": "front", "x0": 520, "y0": 370, "x1": 1145, "y1": 525, "arc_y": 115, "move_start": 5.5, "move_end": d * 0.80, "scale": 0.42, "phase": 3.8},
         ]),

        # S03: Cloud sea — HuaHua STANDS in wooden crescent boat on LEFT waving right paw to send Star #1 onto Sleepy Cloud!
        ("S03", "cloud_sea", 108, {"include_boat": False}, "standing", "wave_right",
         {"size0": 715, "size1": 745, "cx0": 555, "cx1": 585, "foot_y": 858, "foot_frac": 0.935, "pan_x0": -28, "pan_x1": 28, "shadow": False},
         lambda d: [{"t": 0.0, "view": "34_R"}, {"t": round(d * 0.62, 2), "view": "front"}],
         lambda d: blink_beats(d),
         lambda d: [
             {"kind": "moon_boat", "layer": "back", "x0": 540, "y0": 818, "x1": 570, "y1": 818, "move_start": 0.0, "move_end": d, "scale": 0.86, "bob_amp": 4.0, "bob_freq": 1.1},
             {"kind": "sleepy_cloud", "layer": "back", "variant": "yawn", "lit_after": round(d * 0.68, 2), "x": 1390, "y": 595, "scale": 1.08, "bob_amp": 9.0, "bob_freq": 1.2},
             {"kind": "glowing_star", "layer": "front", "x0": 735, "y0": 565, "x1": 1390, "y1": 405, "arc_y": 145, "move_start": round(d * 0.36, 2), "move_end": round(d * 0.70, 2), "scale": 0.88, "phase": 0.5},
         ]),

        # S04: Cloud sea warm closer two-shot — HuaHua stands cozily cradling inside moon boat beside golden-lit Sleepy Cloud + Star #1!
        ("S04", "cloud_sea", 108, {"include_boat": False}, "standing", "cradle_cozy",
         {"size0": 760, "size1": 795, "cx0": 595, "cx1": 610, "foot_y": 866, "foot_frac": 0.935, "pan_x0": 16, "pan_x1": -16, "bg_zoom0": 1.10, "bg_zoom1": 1.16, "zoom_anchor_y": 0.32, "shadow": False},
         lambda d: [{"t": 0.0, "view": "34_R"}, {"t": round(d * 0.46, 2), "view": "front"}],
         lambda d: blink_beats(d, end_sleepy=True),
         lambda d: [
             {"kind": "moon_boat", "layer": "back", "x0": 580, "y0": 822, "x1": 595, "y1": 822, "move_start": 0.0, "move_end": d, "scale": 0.90, "bob_amp": 4.0, "bob_freq": 1.0},
             {"kind": "sleepy_cloud", "layer": "back", "variant": "lit", "x": 1395, "y": 575, "scale": 1.18, "bob_amp": 7.0, "bob_freq": 1.1},
             {"kind": "glowing_star", "layer": "front", "x": 1395, "y": 372, "scale": 0.96, "bob_amp": 7.0, "bob_freq": 1.1, "phase": 0.5},
         ]),

        # S05: Moonlit garden — HuaHua on LEFT visiting Sleepy Bunny sitting cozily on her garden cottage doorstep on RIGHT!
        ("S05", "moonlit_garden", 77, None, "standing", "wave_right",
         {"size0": 745, "size1": 780, "cx0": 635, "cx1": 650, "foot_y": 924, "foot_frac": 0.935, "pan_x0": -24, "pan_x1": 24, "shadow": True},
         lambda d: [{"t": 0.0, "view": "34_R"}, {"t": round(d * 0.58, 2), "view": "front"}],
         lambda d: blink_beats(d),
         lambda d: [
             {"kind": "sleepy_bunny", "layer": "back", "x": 1465, "y": 655, "scale": 1.02, "bob_amp": 0.0},
             {"kind": "glowing_star", "layer": "front", "x0": 820, "y0": 585, "x1": 1155, "y1": 835, "arc_y": 145, "move_start": round(d * 0.42, 2), "move_end": round(d * 0.76, 2), "scale": 0.80, "phase": 1.0},
         ]),

        # S06: Moonlit garden warm closer two-shot — HuaHua firmly grounded on grass path cradling goodnight beside Bunny's porch & Star #2!
        ("S06", "moonlit_garden", 77, None, "standing", "cradle_cozy",
         {"size0": 820, "size1": 860, "cx0": 655, "cx1": 655, "foot_y": 935, "foot_frac": 0.935, "pan_x0": 16, "pan_x1": -16, "bg_zoom0": 1.08, "bg_zoom1": 1.14, "zoom_anchor_y": 0.45, "shadow": True},
         lambda d: [{"t": 0.0, "view": "34_R"}, {"t": round(d * 0.46, 2), "view": "front"}],
         lambda d: blink_beats(d, end_sleepy=True),
         lambda d: [
             {"kind": "sleepy_bunny", "layer": "back", "x": 1465, "y": 645, "scale": 1.08, "bob_amp": 0.0},
             {"kind": "glowing_star", "layer": "front", "x": 1145, "y": 832, "scale": 0.86, "bob_amp": 4.0, "bob_freq": 1.2, "phase": 1.0},
         ]),

        # S07: Lotus pond — HuaHua STANDS on LEFT mossy wooden bank waving right paw to launch Star #3 over smiling green Frog!
        ("S07", "lotus_pond", 314, None, "standing", "wave_right",
         {"size0": 755, "size1": 790, "cx0": 625, "cx1": 640, "foot_y": 932, "foot_frac": 0.935, "pan_x0": -24, "pan_x1": 24, "shadow": True},
         lambda d: [{"t": 0.0, "view": "34_R"}, {"t": round(d * 0.60, 2), "view": "front"}],
         lambda d: blink_beats(d),
         lambda d: [
             {"kind": "sleepy_frog", "layer": "back", "x": 1360, "y": 738, "scale": 1.08, "bob_amp": 3.0, "bob_freq": 1.2},
             {"kind": "glowing_star", "layer": "front", "x0": 815, "y0": 580, "x1": 1360, "y1": 510, "arc_y": 135, "move_start": round(d * 0.42, 2), "move_end": round(d * 0.78, 2), "scale": 0.86, "phase": 2.1},
         ]),

        # S08: Lotus pond warm closer two-shot — HuaHua grounded on LEFT mossy bank (NEVER standing on water!) beside Frog + Star #3!
        ("S08", "lotus_pond", 314, None, "standing", "cradle_cozy",
         {"size0": 815, "size1": 855, "cx0": 640, "cx1": 640, "foot_y": 938, "foot_frac": 0.935, "pan_x0": 14, "pan_x1": -14, "bg_zoom0": 1.06, "bg_zoom1": 1.12, "zoom_anchor_y": 0.46, "shadow": True},
         lambda d: [{"t": 0.0, "view": "34_R"}, {"t": round(d * 0.45, 2), "view": "front"}],
         lambda d: blink_beats(d, end_sleepy=True),
         lambda d: [
             {"kind": "sleepy_frog", "layer": "back", "x": 1370, "y": 745, "scale": 1.14, "bob_amp": 3.0, "bob_freq": 1.2},
             {"kind": "glowing_star", "layer": "front", "x": 1370, "y": 500, "scale": 0.94, "bob_amp": 7.0, "bob_freq": 1.4, "phase": 2.1},
         ]),

        # S09: Star-river journey home — movable wooden crescent boat + prone HuaHua following the 4th warmest star home!
        ("S09", "cloud_sea", 209, {"include_boat": False}, "prone", "talk_cozy",
         {"size0": 775, "size1": 810, "cx0": 785, "cx1": 995, "foot_y": 908, "foot_frac": 0.86, "pan_x0": 30, "pan_x1": -30, "shadow": False},
         lambda d: [{"t": 0.0, "view": "front"}],
         lambda d: blink_beats(d, end_sleepy=True),
         lambda d: [
             {"kind": "moon_boat", "layer": "back", "x0": 770, "y0": 820, "x1": 980, "y1": 820, "move_start": 0.0, "move_end": d, "scale": 0.90, "bob_amp": 5.0, "bob_freq": 1.0},
             {"kind": "glowing_star", "layer": "front", "x0": 1185, "y0": 540, "x1": 1395, "y1": 515, "arc_y": 28, "move_start": 0.0, "move_end": d, "scale": 1.02, "bob_amp": 7.0, "phase": 0.8},
         ]),

        # S10: Back in bedroom — HuaHua grounded beside Taozi's headboard & pillow placing Star #4 onto the pillow corner!
        ("S10", "cozy_bedroom", 88, None, "standing", "cradle_cozy",
         {"size0": 820, "size1": 860, "cx0": 690, "cx1": 690, "foot_y": 932, "foot_frac": 0.935, "pan_x0": -16, "pan_x1": 16, "bg_zoom0": 1.06, "bg_zoom1": 1.12, "zoom_anchor_y": 0.44, "shadow": True},
         lambda d: [{"t": 0.0, "view": "34_R"}, {"t": round(d * 0.50, 2), "view": "front"}],
         lambda d: blink_beats(d, end_sleepy=True),
         lambda d: [
             {"kind": "bedside_pillow", "layer": "back", "x": 1505, "y": 805, "scale": 1.15, "bob_amp": 0.0},
             {"kind": "glowing_star", "layer": "front", "x0": 850, "y0": 635, "x1": 1335, "y1": 665, "arc_y": 105, "move_start": round(d * 0.12, 2), "move_end": round(d * 0.56, 2), "scale": 0.90, "phase": 0.4},
         ]),

        # S11: HuaHua drowsily nestling down right next to Taozi's pillow & warm 4th star
        ("S11", "cozy_bedroom", 88, None, "prone", "talk_cozy",
         {"size0": 830, "size1": 865, "cx0": 800, "cx1": 835, "foot_y": 946, "foot_frac": 0.86, "pan_x0": -14, "pan_x1": 14, "shadow": True},
         lambda d: [{"t": 0.0, "view": "front"}],
         lambda d: [{"t": 0.0, "eye": "sleepy"}, {"t": round(d * 0.65, 2), "eye": "happy"}],
         lambda d: [
             {"kind": "bedside_pillow", "layer": "back", "x": 1510, "y": 812, "scale": 1.15, "bob_amp": 0.0},
             {"kind": "glowing_star", "layer": "front", "x": 1320, "y": 672, "scale": 0.86, "bob_amp": 5.0, "phase": 0.4},
         ]),

        # S12: Curled sleeping HuaHua snuggled right against Taozi's cozy pillow with Star #4 warmly guarding her cheek — captionless!
        ("S12", "cozy_bedroom", 88, None, "sleeping", "deep_sleep",
         {"size0": 875, "size1": 925, "cx0": 920, "cx1": 935, "foot_y": 950, "foot_frac": 0.82, "pan_x0": -12, "pan_x1": 12, "bg_zoom0": 1.04, "bg_zoom1": 1.10, "zoom_anchor_y": 0.44, "shadow": True},
         lambda d: [{"t": 0.0, "view": "front"}],
         lambda d: [{"t": 0.0, "eye": "happy"}],
         lambda d: [
             {"kind": "bedside_pillow", "layer": "back", "x": 1520, "y": 818, "scale": 1.16, "bob_amp": 0.0},
             {"kind": "glowing_star", "layer": "front", "x": 1285, "y": 680, "scale": 0.84, "bob_amp": 4.0, "bob_freq": 1.0, "phase": 0.4},
         ]),
    ]

    shots_out = []
    for i, (sid, theme, seed, pal, mode, action, framing, ht_fn, eb_fn, props_fn) in enumerate(raw_specs):
        s0, s1 = cuts[i], cuts[i + 1]
        dur = max(0.5, s1 - s0)
        scene_cfg: dict = {"theme": theme, "seed": seed}
        if pal is not None:
            scene_cfg["palette"] = pal
        shots_out.append({
            "id": sid,
            "start": s0,
            "end": s1,
            "scene": scene_cfg,
            "actor_mode": mode,
            "action": action,
            "framing": framing,
            "head_turns": ht_fn(dur),
            "eye_beats": eb_fn(dur),
            "props": props_fn(dur),
        })

    story = {
        "title": "晚安，桃子妹妹和花花",
        "character_dir": "../../characters/huahua",
        "audio_path": "mixed_5min.wav",
        "timings_path": "timings.json",
        "audio_offset": 0.0,
        "fps": 30,
        "width": 1920,
        "height": 1080,
        "transition_sec": 0.30,
        "dim_start_sec": round(max(0.0, total_dur - 75.0), 2),
        "dim_max": 0.34,
        "captions": caps,
        "shots": shots_out,
    }
    (EP_DIR / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return story


def main() -> None:
    import sys
    if "--storyboard-only" in sys.argv:
        timings = json.loads((EP_DIR / "timings.json").read_text(encoding="utf-8"))
        story = build_12_shot_storyboard(timings)
        print(f"STORYBOARD UPDATED: {len(story['shots'])} narrative shots with props -> story.json")
        return
    timings = apply_t80_and_remap()
    ebur = mix_lullaby_audio(timings)
    story = build_12_shot_storyboard(timings)
    print(json.dumps({
        "durationSec": timings["duration"],
        "durationMin": round(timings["duration"] / 60.0, 2),
        "wordCount": len(timings["words"]),
        "captionCount": len(timings["captions"]),
        "shotCount": len(story["shots"]),
        "grossCpsAvg": timings["qc"]["grossCpsAvg"],
        "grossCpsMin": timings["qc"]["grossCpsMin"],
        "grossCpsMax": timings["qc"]["grossCpsMax"],
        "dimStartSec": story["dim_start_sec"],
    }, ensure_ascii=False, indent=2))
    print("--- EBUR128 ---\n" + ebur)


if __name__ == "__main__":
    main()
