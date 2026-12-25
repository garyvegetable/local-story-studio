---
name: stickman-free-studio
description: "零 API 成本、中文优先的本地火柴人/白板/像素/CRT/3D手绘动画视频工坊。仅保留 MIT 渲染核心与 CC0/CC-BY 离线音效库，已物理剥离所有付费/返佣 API 脚本。"
---

# Stickman Free Studio（净版 · 零付费 API · 中文优先）

基于 `doorlessai/stickman-video-director`（MIT）提取的最小可执行核心：**0 付费生图 API、0 视频模型账单、0 赞助商引导**。

## 原创 IP 角色引擎（推荐 · 替代火柴人）

- **「阿橘 · A-Ju」参数化骨骼模块**：`assets/ip/a_ju.mjs`（`@napi-rs/canvas` Skia 2D，**零生图 API**）
  - 标志特征：焦糖橘针织冷帽（物理晃动毛球 + 缺口猫耳）、琥珀金圆框大眼镜（支持警报雷达反射）、鼠尾草绿连帽衫、三阶赛璐璐体积光影与暖棕墨线。
  - 支持 7 种表情预设（`awake`/`sleepy`/`panic`/`thinking`/`calm`/`sleeping`/`happy`）、5 种站姿（`idle`/`pointRight`/`panic`/`thinking`/`wave`）、真实枕头凹陷卧床绑定 `drawAJuInBed`，以及 **30fps 音频 RMS 口型驱动**。
  - 示范工程：`projects/aju-sleep-v2/`（含 `aju_model_sheet.png`、`cover_aju_1080p.png`、侧链闪避 `-16 LUFS` 48kHz 混音与逐字高亮字幕）。

## 5 套纯代码零成本引擎（B6 Metal GPU 已验证）

| 风格 | 引擎脚本 | 依赖 | 适合题材 |
| :--- | :--- | :--- | :--- |
| **IP 插画解说（推荐）** | `assets/ip/a_ju.mjs` + `@napi-rs/canvas` | Node 22 + Skia + FFmpeg | 知识科普、心理、商业、故事日更（质感远超火柴人） |
| **B9 · 逐笔白板手绘** | `scripts/b9_sketch_kit.py` + `scripts/b9_check_stroke_schedule.py` + `cjk_fonts.py` | Python 3.12 + Pillow + FFmpeg | 知识科普、概念拆解、白板推演 |
| **B7 · 像素剧场** | `scripts/b7_pure_pixel_kit.py` + `scripts/b7_pixel_primitives.py` + `scripts/b7_reflective_ending.py` | Python 3.12 + Pillow + FFmpeg | 反转短故事、生活寓言、选择博弈 |
| **B3 · 复古 CRT 电视** | `scripts/b3_crt_engine.py`（横屏）/ `scripts/b3-graphics.mjs`（横竖屏） | Python/Node + Pillow/Canvas + FFmpeg | 冷知识、都市怪谈、深夜播报风 |
| **B10 · 生活哲思风** | `scripts/b10_captions.py` + `examples/b10-window/` | Python 3.12 + Pillow + NumPy + SciPy + FFmpeg | 无旁白/轻旁白情绪短片、习惯养成 |
| **B6 · Studio 62（3D 手绘）** | `assets/b6/studio/` + `scripts/b6_author/` | Python 3.12 + `wgpu 0.33.0` + `resvg-py 0.5.0`（Apple M5 Metal 已实测可用；沙盒内需放开 GPU 访问） | 运镜感强、空间纵深明显的卡通科普/故事 |

> 若将来需要带位图素材的 B1/B2/B4/B5/B8：先用本机量化模型或 SVG 生成白底图，再用 `scripts/b-cutout.mjs`（`sharp` 四角种子四连通去底）抠图，**不要接入付费返佣 API**。

## 默认工具链（中文优先）

- **Python 环境**：使用本目录 `.venv/bin/python`（Python 3.12，避免 Python 3.14 轮子兼容坑）。
- **配音与词级时间戳（双引擎，默认推荐离线 Qwen3-TTS）**：
  - **100% 离线可商用（推荐 · Apache-2.0 / MIT）**：
    - `.venv-tts/bin/python scripts/qwen3-tts-narrate.py script.json out_dir --speaker dylan`
    - 引擎：`mlx-audio` + `Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit`（默认，快，**注意：`0b6` 在 `mlx_audio` 中会静默丢弃 `instruct`**）或 **`Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit`**（真正支持 `instruct`）+ `Qwen3-ForcedAligner-0.6B-8bit`；支持逐句独立种子、`-54 dB` 柔尾裁剪、`--cps-min/--cps-max` 自动语速闸门重试与 `dylan`/`uncle_fu`/`vivian`/`serena`/`sohee` 等 9 个音色；需在非沙盒 Metal GPU 环境下运行。
  - **免下载在线备选（Edge 非官方接口）**：
    - `node scripts/edge-tts-narrate.mjs script.json out_dir`
    - 默认音色：`zh-CN-YunxiNeural`；免 Key 免费，无 SLA 保证，长期商用建议切回上面的 `qwen3-tts-narrate.py`。
- **中文字体**：调用 `cjk_fonts.py`（`hand`=翩翩体 `HanziPen SC`、`marker`=手札体 `Hannotate SC`、`round`=圆体 `Yuanti SC`、`sans`=苹方 `PingFang SC`）。内置 `assets/fonts/*.ttf` 仅为拉丁/西里尔/越南文 OFL 字体，**不含中文**。
- **离线音效与 BGM**：`assets/b-audio-library/`（774 个音效/转场 + 31 首 BGM + 85 个 stinger）。
  - 检索与导出：`node scripts/audio-library.mjs recommend --style B9 --beat diagram --limit 5`、`export --ids ... --out <project>/audio`
  - **商用合规红线**：代码为 MIT，但音频含 **CC BY 3.0/4.0**（尤其是 31 首 Kevin MacLeod BGM 及部分音效），发布时把导出目录生成的 `CREDITS.md` 署名贴进简介并说明剪辑/混音改动。
- **混音与封装**：`scripts/b-audio-mixer.mjs` + `scripts/b-mux.mjs`（纯 FFmpeg，`normalize=0` + `alimiter` 保人声响度）。

## 4 步极简工作流

1. **定脚本与分镜**：写 `script.json`（含 `shot`、`text`、`caption`）与 3 秒钩子；优先用视觉隐喻（如焦虑=仓鼠轮、注意力=电量条）。
2. **先出 20 秒带声样片**：跑 `edge-tts-narrate.mjs` 拿 `narration.wav` + `words.json` + `captions.json` + `timings.json`。
3. **单一时间轴渲染**：所有动作、镜头切换、单笔绘制、音效触发均从 `timings.json` / `words.json` 读取，禁止各写各的硬编码秒数；B9 必跑 `b9_check_stroke_schedule.py` 校验 `peak_simultaneous_writing == 1`。
4. **混音压制与抽帧验收**：导出选中音效的 `CREDITS.md`，跑 `b-audio-mixer.mjs` 混音并封装 `1080p` MP4；用 `ffprobe` 校验流信息并抽关键帧核查中文字体零方框、无越界、音画同步。

## 已物理剥离的模块

- `scripts/apimart-image.mjs`、`scripts/openspeaker-tts.mjs`、`scripts/gemini-media.mjs`、`scripts/b4-lock-region.mjs`
- `assets/b6/studio/bin/*`（预编译二进制已删，启用 B6 时在本机跑 `.venv/bin/python assets/b6/studio/build.py` 由 `src/stage.cpp` 自编）
- 原仓 114 份审查/返佣文档与 ~900 MB 演示视频

## 标题与睡前故事配方参考

- `references/youtube-title-formats.md`（保留的 30 套高点击标题结构）
- `references/bedtime-story-recipe.md`（儿童睡前故事已实测锁定的黄金语速 `0.80×` 暖毡 EQ、`140 字/分钟`、音色选型、`Meditation Impromptu 01` + `ylmir-rain` 混音及画面暗灯规范）
