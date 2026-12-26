"""Mandarin Chinese 8-Viseme Mapper & Forced-Alignment Timeline Builder.

Maps Mandarin syllables into HuaHua's 8 mouth shapes (`X, M, E, A, O, U, I, F`):
  - `X`: resting closed cat smile (`w`) — silence / pauses
  - `M`: pressed bilabial closure (`b / p / m`) — anticipatory 40ms lead-in
  - `F`: light alveolar/labiodental teeth/lip contact (`f / s / sh / x / z / c / l / r`)
  - `A`: wide open (`a / ai / an / ang / ao`)
  - `O`: rounded mid-open (`o / uo / ou / ong`)
  - `U`: pursed small round (`u / v / wu / yu`)
  - `I`: wide smile vowel (`i / yi / in / ing`)
  - `E`: gentle mid-open (`e / ei / en / eng / er`)

Covers 100% of the 288 unique characters in `star-postman-5min/timings.json` plus
common bedtime-story vocabulary, with clean deterministic fallback for any unseen CJK char.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VALID_VISEMES = frozenset({"X", "M", "E", "A", "O", "U", "I", "F"})

# Complete hand-verified Mandarin phonetic viseme dictionary (all 288 story chars + common bedtime chars)
CHAR_VISEMES: dict[str, list[str]] = {
    # Numbers & common particles
    "一": ["I"], "二": ["E"], "三": ["F", "A"], "四": ["F", "I"], "五": ["U"],
    "六": ["F", "I", "O"], "七": ["I"], "八": ["M", "A"], "九": ["I", "O"], "十": ["F", "I"],
    "上": ["F", "A"], "下": ["F", "I", "A"], "不": ["M", "U"], "个": ["E"], "了": ["F", "E"],
    "的": ["E"], "地": ["I"], "得": ["E"], "着": ["F", "E"], "呢": ["E"], "吧": ["M", "A"],
    "啦": ["F", "A"], "呀": ["I", "A"], "哦": ["O"], "啊": ["A"], "嘛": ["M", "A"],
    "哈": ["A"], "呼": ["U", "O"], "乎": ["U"], "哇": ["U", "A"], "嗡": ["U", "E"],
    # Pronouns & family
    "你": ["I"], "我": ["U", "O"], "他": ["A"], "她": ["A"], "它": ["A"],
    "们": ["M", "E"], "自": ["F", "I"], "己": ["I"], "大": ["A"], "小": ["I", "A", "O"],
    "妹": ["M", "E", "I"], "姐": ["I", "E"], "爸": ["M", "A"], "妈": ["M", "A"],
    "宝": ["M", "A", "O"], "贝": ["M", "E", "I"], "乖": ["U", "A", "I"],
    "桃": ["A", "O"], "子": ["F", "I"], "花": ["U", "A"], "橘": ["U"], "阿": ["A"],
    "猫": ["M", "A", "O"], "兔": ["U"], "刺": ["F", "I"], "猬": ["U", "E", "I"],
    "蛙": ["U", "A"], "虫": ["O"], "鸟": ["I", "A", "O"], "熊": ["I", "O"],
    # Time, sky, nature
    "今": ["I"], "天": ["I", "A"], "夜": ["I", "E"], "晚": ["U", "A"], "安": ["A"],
    "明": ["M", "I"], "早": ["F", "A", "O"], "月": ["U", "E"], "亮": ["F", "I", "A"],
    "星": ["F", "I"], "云": ["U"], "风": ["F", "E"], "雨": ["U"], "雪": ["U", "E"],
    "阳": ["I", "A"], "光": ["U", "A"], "空": ["O"], "山": ["F", "A"], "水": ["F", "U", "E", "I"],
    "河": ["E"], "海": ["A", "I"], "塘": ["A"], "波": ["M", "O"], "浪": ["F", "A"],
    "树": ["F", "U"], "林": ["F", "I"], "森": ["F", "E"], "木": ["M", "U"], "松": ["F", "O"],
    "橡": ["F", "I", "A"], "棵": ["E"], "叶": ["I", "E"], "草": ["F", "A", "O"],
    "苔": ["A", "I"], "荷": ["E"], "瓣": ["M", "A"], "苞": ["M", "A", "O"], "朵": ["U", "O"],
    "果": ["U", "O"], "蘑": ["M", "O"], "菇": ["U"], "石": ["F", "I"], "坡": ["M", "O"],
    "洞": ["O"], "路": ["F", "U"], "桥": ["I", "A", "O"], "阶": ["I", "E"],
    "萤": ["I"], "火": ["U", "O"],
    # Bedroom, house, objects
    "房": ["F", "A"], "屋": ["U"], "门": ["M", "E"], "窗": ["U", "A"], "户": ["U"],
    "帘": ["F", "I", "A"], "床": ["U", "A"], "枕": ["E"], "被": ["M", "E", "I"],
    "毯": ["A"], "垫": ["I", "A"], "柜": ["U", "E", "I"], "台": ["A", "I"],
    "灯": ["E"], "盏": ["A"], "囱": ["O"], "烟": ["I", "A"], "船": ["U", "A"],
    "艘": ["F", "O"], "邮": ["I", "O"], "信": ["F", "I"], "包": ["M", "A", "O"],
    "帽": ["M", "A", "O"], "衣": ["I"], "巾": ["I"], "布": ["M", "U"], "棉": ["M", "I", "A"],
    "绒": ["F", "O"], "毛": ["M", "A", "O"], "线": ["F", "I", "A"], "糖": ["A"],
    "米": ["M", "I"], "粉": ["F", "E"], "蛋": ["A"], "照": ["A", "O"], "片": ["M", "I", "A"],
    "书": ["F", "U"], "画": ["U", "A"], "铃": ["F", "I"], "伞": ["F", "A"],
    # Body & feelings
    "头": ["O"], "顶": ["I"], "脸": ["F", "I", "A"], "颊": ["I", "A"], "眼": ["I", "A"],
    "睛": ["I"], "巴": ["M", "A"], "口": ["O"], "手": ["F", "O"], "脚": ["I", "A", "O"],
    "丫": ["I", "A"], "肚": ["U"], "背": ["M", "E", "I"], "肉": ["F", "O"], "怀": ["U", "A", "I"],
    "心": ["F", "I"], "梦": ["M", "O"], "盹": ["U"], "欠": ["I", "A"], "息": ["F", "I"],
    # Colors & qualities
    "黑": ["E", "I"], "白": ["M", "A", "I"], "灰": ["U", "E", "I"], "红": ["O"],
    "黄": ["U", "A"], "绿": ["F", "U"], "蓝": ["F", "A"], "紫": ["F", "I"], "青": ["I"],
    "棕": ["F", "O"], "金": ["I"], "彩": ["F", "A", "I"], "色": ["F", "E"], "淡": ["A"],
    "浅": ["I", "A"], "深": ["F", "E"], "晶": ["I"], "暖": ["U", "A"], "温": ["U", "E"],
    "柔": ["F", "O"], "软": ["F", "U", "A"], "轻": ["I"], "慢": ["M", "A"], "快": ["U", "A", "I"],
    "甜": ["I", "A"], "香": ["F", "I", "A"], "好": ["A", "O"], "美": ["M", "E", "I"],
    "静": ["I"], "悄": ["I", "A", "O"], "微": ["U", "E", "I"], "细": ["F", "I"],
    "圆": ["U", "A"], "弯": ["U", "A"], "尖": ["I", "A"], "胖": ["M", "A"], "长": ["A"],
    "老": ["F", "A", "O"], "古": ["U"], "满": ["M", "A"], "紧": ["I"], "直": ["I"],
    "正": ["E"], "最": ["F", "U", "E", "I"], "太": ["A", "I"], "很": ["E"], "真": ["E"],
    # Verbs & actions (bedtime story corpus)
    "睡": ["F", "U", "E", "I"], "闭": ["M", "I"], "眯": ["M", "I"], "看": ["A"],
    "见": ["I", "A"], "听": ["I"], "觉": ["U", "E"], "想": ["F", "I", "A"], "笑": ["F", "I", "A", "O"],
    "喜": ["F", "I"], "欢": ["U", "A"], "告": ["A", "O"], "诉": ["F", "U"], "说": ["F", "U", "O"],
    "唱": ["A"], "抱": ["M", "A", "O"], "拉": ["F", "A"], "拢": ["F", "O"], "裹": ["U", "O"],
    "盖": ["A", "I"], "铺": ["M", "U"], "护": ["U"], "守": ["F", "O"], "陪": ["M", "E", "I"],
    "伏": ["F", "U"], "蜷": ["U", "A"], "坐": ["F", "U", "O"], "站": ["A"], "跪": ["U", "E", "I"],
    "踮": ["I", "A"], "走": ["F", "O"], "来": ["F", "A", "I"], "去": ["U"], "回": ["U", "E", "I"],
    "出": ["U"], "进": ["I"], "过": ["U", "O"], "到": ["A", "O"], "往": ["U", "A"],
    "沿": ["I", "A"], "穿": ["U", "A"], "飞": ["F", "E", "I"], "飘": ["M", "I", "A", "O"],
    "吹": ["U", "E", "I"], "落": ["F", "U", "O"], "划": ["U", "A"], "挥": ["U", "E", "I"],
    "捧": ["M", "E"], "提": ["I"], "放": ["F", "A"], "打": ["A"], "扑": ["M", "U"],
    "贴": ["I", "E"], "挂": ["U", "A"], "戴": ["A", "I"], "带": ["A", "I"], "拼": ["M", "I"], "变": ["M", "I", "A"],
    "发": ["F", "A"], "开": ["A", "I"], "合": ["E"], "停": ["I"], "休": ["F", "I", "O"],
    "住": ["U"], "留": ["F", "I", "O"], "剩": ["F", "E"], "做": ["F", "U", "O"],
    "动": ["O"], "冒": ["M", "A", "O"], "映": ["I"], "晒": ["F", "A", "I"], "送": ["F", "O"],
    "迷": ["M", "I"], "倒": ["A", "O"], "起": ["I"], "继": ["I"], "续": ["F", "U"],
    "现": ["F", "I", "A"], "任": ["F", "E"], "务": ["U"], "像": ["F", "I", "A"], "是": ["F", "I"],
    "有": ["I", "O"], "在": ["F", "A", "I"], "也": ["I", "E"], "就": ["I", "O"], "再": ["F", "A", "I"],
    "先": ["F", "I", "A"], "刚": ["A"], "已": ["I"], "经": ["I"], "只": ["I"], "别": ["M", "I", "E"],
    "和": ["E"], "把": ["M", "A"], "向": ["F", "I", "A"], "从": ["F", "O"], "为": ["U", "E", "I"],
    # Spatial & measure words
    "里": ["F", "I"], "外": ["U", "A", "I"], "前": ["I", "A"], "后": ["O"], "边": ["M", "I", "A"],
    "旁": ["M", "A"], "间": ["I", "A"], "处": ["U"], "围": ["U", "E", "I"], "方": ["F", "A"],
    "面": ["M", "I", "A"], "第": ["I"], "几": ["I"], "差": ["A"], "样": ["I", "A"],
    "道": ["A", "O"], "点": ["I", "A"], "颗": ["E"], "只": ["I"], "条": ["I", "A", "O"],
    # Phase 4 pure HuaHua bedtime story vocabulary
    "俯": ["F", "U"], "准": ["U", "E"], "卧": ["U", "O"], "园": ["U", "A"], "垂": ["U", "E", "I"],
    "备": ["M", "E", "I"], "嫩": ["E"], "室": ["F", "I"], "岸": ["A"], "形": ["F", "I"],
    "扇": ["F", "A"], "拱": ["O"], "摇": ["I", "A", "O"], "晃": ["U", "A"], "曳": ["I", "E"],
    "朝": ["A", "O"], "板": ["M", "A"], "柳": ["F", "I", "O"], "浮": ["F", "U"], "爬": ["M", "A"],
    "纱": ["F", "A"], "绵": ["M", "I", "A"], "要": ["I", "A", "O"], "身": ["F", "E"], "转": ["U", "A"],
    "远": ["U", "A"], "露": ["F", "U"], "靠": ["A", "O"], "顺": ["F", "U", "E"],
}

PUNCTUATION = set("，。、！？；：“”‘’（）《》—…·,.!?;:\"'()[] \t\r\n")


def char_to_visemes(ch: str) -> list[str]:
    """Return ordered list of viseme keys (`X/M/E/A/O/U/I/F`) for a single character."""
    ch = ch.strip()
    if not ch or ch in PUNCTUATION:
        return ["X"]
    if ch in CHAR_VISEMES:
        return CHAR_VISEMES[ch]
    # Deterministic fallback for any rare unseen CJK character (gentle open-mid)
    if "\u4e00" <= ch <= "\u9fff":
        return [["A"], ["E"], ["O"], ["I"], ["U"]][ord(ch) % 5]
    # Basic ASCII vowel heuristic
    low = ch.lower()
    if low in ("m", "b", "p"):
        return ["M"]
    if low in ("f", "v", "s", "z"):
        return ["F"]
    if low == "a":
        return ["A"]
    if low == "o":
        return ["O"]
    if low in ("u", "w"):
        return ["U"]
    if low in ("i", "y"):
        return ["I"]
    return ["E"]


def align_visemes(
    timings_path: str | Path,
    t_start: float,
    duration: float,
    fps: int = 30,
) -> list[str]:
    """Convert `timings.json` word timestamps into a per-frame viseme list of length `round(duration * fps)`.

    Applies:
      - 40ms bilabial (`M`) anticipatory lead-in for natural Chinese consonant closure
      - Frame-rate quantization with 2-frame anti-chatter smoothing (preserving `M` and `X`)
    """
    n_frames = max(1, round(duration * fps))
    timings = json.loads(Path(timings_path).read_text(encoding="utf-8"))
    words: list[dict[str, Any]] = [
        w for w in timings.get("words", [])
        if t_start - 0.15 <= float(w.get("start", 0.0)) <= t_start + duration + 0.05
    ]

    events: list[tuple[float, float, str]] = []
    for w in words:
        ch = str(w.get("text", w.get("word", ""))).strip()
        if not ch or ch in PUNCTUATION:
            continue
        ws = max(0.0, float(w["start"]) - t_start)
        we = max(ws + 0.075, float(w["end"]) - t_start)
        seq = char_to_visemes(ch)
        lead = 0.04
        span = we - ws

        if seq[0] == "M" and len(seq) > 1:
            t_a = max(0.0, ws - lead)
            t_b = min(we, t_a + min(0.085, span * 0.35))
            events.append((t_a, t_b, "M"))
            rem = seq[1:]
            step = max(0.04, (we - t_b) / len(rem))
            for i, v in enumerate(rem):
                events.append((t_b + i * step, t_b + (i + 1) * step, v))
        else:
            step = max(0.04, span / len(seq))
            for i, v in enumerate(seq):
                ta = max(0.0, ws - lead) + i * step
                tb = ws + (i + 1) * step
                events.append((ta, tb, v))

    vis = ["X"] * n_frames
    for fi in range(n_frames):
        t = fi / fps
        for ta, tb, v in events:
            if ta <= t < tb:
                vis[fi] = v
                break

    # Anti-chatter pass: suppress 1-frame isolated vowel spikes (never drop M closures or X pauses)
    if n_frames >= 3:
        smoothed = vis[:]
        for i in range(1, n_frames - 1):
            if vis[i] not in ("M", "X") and vis[i] != vis[i - 1] and vis[i - 1] == vis[i + 1]:
                smoothed[i] = vis[i - 1]
        vis = smoothed
    return vis
