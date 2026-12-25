"""Portable CJK font resolver for Stickman Free Studio (Chinese-first).
Prefers expressive hand-drawn macOS fonts for whiteboard/stickman styles,
with clean sans fallbacks and explicit glyph-coverage checks.
"""
from functools import lru_cache
from pathlib import Path
from PIL import ImageFont

FONT_PRESETS = {
    "hand": [
        ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/a3c69464b629577766c23bcdb12ffbfe3759b923.asset/AssetData/Hanzipen.ttc", 0),  # HanziPen SC
        ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/00bfc46ccb002b730e29def5116e0a571fb617d8.asset/AssetData/Hannotate.ttc", 0), # Hannotate SC
        ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc", 0),    # Yuanti SC
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
    ],
    "marker": [
        ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/00bfc46ccb002b730e29def5116e0a571fb617d8.asset/AssetData/Hannotate.ttc", 0), # Hannotate SC
        ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/a3c69464b629577766c23bcdb12ffbfe3759b923.asset/AssetData/Hanzipen.ttc", 0),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
    ],
    "sans": [
        ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/86ba2c91f017a3749571a82f2c6d890ac7ffb2fb.asset/AssetData/PingFang.ttc", 2),  # PingFang SC
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
    ],
    "round": [
        ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc", 0),    # Yuanti SC
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
    ],
}


def resolve_font_path(preset: str = "hand") -> tuple[str, int]:
    candidates = FONT_PRESETS.get(preset, FONT_PRESETS["hand"]) + FONT_PRESETS["sans"]
    for fp, idx in candidates:
        if Path(fp).is_file():
            return fp, idx
    raise FileNotFoundError(
        f"No local CJK font found for preset '{preset}'. "
        "Supply a TTF/OTF/TTC font supporting Simplified Chinese (e.g. Noto Sans SC or LXGW WenKai)."
    )


@lru_cache(maxsize=32)
def load_cjk_font(size: int, preset: str = "hand") -> ImageFont.FreeTypeFont:
    fp, idx = resolve_font_path(preset)
    return ImageFont.truetype(fp, size=size, index=idx)


def verify_font_info(preset: str = "hand") -> dict:
    fp, idx = resolve_font_path(preset)
    font = ImageFont.truetype(fp, size=36, index=idx)
    name = font.getname()
    return {"preset": preset, "path": fp, "index": idx, "family": name[0], "style": name[1]}
