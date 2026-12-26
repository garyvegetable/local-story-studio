#!/usr/bin/env python3
"""Apply the user-approved cal_s1_t80 filter chain (atempo=0.80 + warm tilt EQ)
to all 35 existing tts_qwen3/line_XX.wav files, insert calm bedtime gaps,
and proportionally re-map words/captions/shots/rms with zero drift."""
import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

project_dir = Path(__file__).resolve().parent
tts_dir = project_dir / "tts_qwen3"
out_dir = project_dir / "tts_t80"
out_dir.mkdir(parents=True, exist_ok=True)

# Preserve V2 unscaled timings once
raw_backup = project_dir / "timings_v2_raw.json"
if not raw_backup.exists():
    shutil.copy2(project_dir / "timings.json", raw_backup)
timings_old = json.loads(raw_backup.read_text(encoding="utf-8"))
spec = json.loads((project_dir / "script.json").read_text(encoding="utf-8"))

old_captions = timings_old["captions"]
old_words = timings_old["words"]
old_qc_lines = timings_old["qc"]["lines"]

FILTER = "atempo=0.80,equalizer=f=220:t=q:w=1.2:g=1.5,equalizer=f=3600:t=q:w=1.0:g=-2.5"
SR = 48000

def gap_for_shot(shot_id: int, is_refrain: bool, is_last: bool) -> float:
    if is_last:
        return 0.0
    if shot_id <= 3:
        return 1.25 if is_refrain else 0.95
    if shot_id <= 6:
        return 1.55 if is_refrain else 1.10
    if shot_id == 7:
        return 1.45
    return 2.20 if is_refrain else 1.85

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
        ["ffmpeg", "-v", "error", "-y", "-i", str(src_wav), "-af", FILTER,
         "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav)],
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
    is_last = (i == len(old_captions) - 1)
    gap = gap_for_shot(shot_id, is_refrain, is_last)
    if gap > 0:
        g = np.zeros(int(SR * gap), dtype=np.float32)
        chunks.append(g)
        cursor += len(g)

    # Re-map every character timestamp belonging to this line proportionally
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
    new_captions.append({"start": c_start, "end": c_end, "text": text, "shot": shot_id})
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

narration_wav = project_dir / "narration.wav"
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

(project_dir / "timings.json").write_text(json.dumps(new_timings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(project_dir / "words.json").write_text(json.dumps(new_words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(project_dir / "captions.json").write_text(
    json.dumps([{k: c[k] for k in ("start", "end", "text")} for c in new_captions], ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)

# Refresh 30fps RMS envelope
hop = SR // 30
rms = [float(np.sqrt(np.mean(full[j : j + hop] ** 2))) for j in range(0, len(full), hop)]
p95 = max(1e-6, float(np.percentile(rms, 95)))
(project_dir / "rms.json").write_text(
    json.dumps({"fps": 30, "values": [round(min(1.0, r / p95), 4) for r in rms]}),
    encoding="utf-8",
)

print(json.dumps({
    "narrationWav": str(narration_wav),
    "durationSec": round(duration, 3),
    "wordCountOld": len(old_words),
    "wordCountNew": len(new_words),
    "captionCount": len(new_captions),
    "shotCount": len(shots),
    "grossCpsAvg": new_timings["qc"]["grossCpsAvg"],
    "grossCpsMin": new_timings["qc"]["grossCpsMin"],
    "grossCpsMax": new_timings["qc"]["grossCpsMax"],
}, ensure_ascii=False, indent=2))
