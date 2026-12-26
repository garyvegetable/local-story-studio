# Local Story Studio（零付费 API 本地中文动画与绘本工坊）

> **0 付费生图 API · 0 视频模型账单 · 0 订阅锁定 · 100% 本机可复现**  
> 一套面向中文创作者的本地 1080p 动画工坊，共享离线 **Qwen3-TTS 1.7B + ForcedAligner（MLX）** 配音对齐管线、睡前暖毡音频配方与中文字体/混音工具，内置**三大不同用途的成熟动画引擎路线**，开箱即用。

![花花 5 分钟晚安动画 12 镜终审总览](projects/huahua-studio/episodes/goodnight-taozi-5min/final_5min_qc_sheet.png)

---

## 三大零成本动画路线（按用途选用）

| 路线 | 代表作品 / 目录 | 渲染架构 | 最适合的场景 | 关键亮点 |
| :--- | :--- | :--- | :--- | :--- |
| **① 阿橘矢量骨骼引擎** | [`assets/ip/a_ju.mjs`](assets/ip/a_ju.mjs)<br>[`projects/aju-sleep-v2/`](projects/aju-sleep-v2/) | Node `@napi-rs/canvas` (Skia 2D) | 知识科普、职场心理、商业解说、高频日更 | 纯代码矢量角色零漂移、7 表情 + 5 站姿、真实词级逐字金色高亮、`-16.4 LUFS` 侧链闪避 |
| **② 绘本插画电影流** | [`projects/star-postman-5min/`](projects/star-postman-5min/)<br>[`scripts/mflux-plates.py`](scripts/mflux-plates.py) | 本机 `mflux` (`FLUX.2 Klein 4B Q4`) 生图 + `@napi-rs/canvas` 2.5D 动效 | 高审美儿童绘本、睡前故事、情绪短片 | **100% 本地离线生图**（16GB M5 峰值仅 `4.55 GB` MLX 内存、单张 `1344×752` 约 `50s`）、多参考图跨场景锁角、Ken Burns 运镜、最后 95s 渐变暗灯 |
| **③ 花花 2D 水彩骨骼 + 程序化场景引擎** | [`projects/huahua-studio/`](projects/huahua-studio/) | Python 2D ARAP 网格变形 + `resvg_py` 程序化水彩场景 | 带真实中文口型、肢体表演、多场景复用的系列 IP 动画 | 64 件分层水彩资产包（`0.00px` 肚子牵连、`0.17px` 趴卧锁脸）、8 口型中文强制对齐、4 套参数化水彩背景 + 可复用故事配角、`story_runner.py` 6 秒极速预览 & 多核并行渲染 |

---

## 路线 ③ 亮点：花花 2D 水彩骨骼 + 程序化场景引擎（`projects/huahua-studio/`）

- **原创水彩 IP「花花 · HuaHua」资产包**（[`characters/huahua/manifest.json`](projects/huahua-studio/characters/huahua/manifest.json)）：64 张分层透明 PNG，涵盖站姿分体（无臂躯干 + 正/背掌双臂 + 正面 / 左 3/4 / 右 3/4 头部）、趴卧、蜷睡三态与 4 眼型 × 8 中文口型。
- **程序化水彩绘本舞台**（[`engine/watercolor_stage.py`](projects/huahua-studio/engine/watercolor_stage.py) + [`engine/story_props.py`](projects/huahua-studio/engine/story_props.py)）：零一次性 AI 底图，基于冷压 300gsm 水彩纸肌理、湿边颜料沉淀与 4 平面 2.5D 视差，内置 `cozy_bedroom` / `moonlit_garden` / `cloud_sea` / `lotus_pond` 四套主题与可复用配角道具（小云朵、门廊小兔子、荷叶小青蛙、月亮船、飞行星光），换 `seed` 即可为新故事无限生成新画面。
- **声明式 JSON 分镜与多核并行渲染**（[`story_runner.py`](projects/huahua-studio/story_runner.py)）：
  - 精选 4 场景 1080p 有声演示样片：[huahua_phase3_demo_1080p.mp4](projects/huahua-studio/huahua_phase3_demo_1080p.mp4)（`5.95 MB`）
  - 5 分钟完整剧集剧本、分镜 JSON 与终审拼图：[`episodes/goodnight-taozi-5min/`](projects/huahua-studio/episodes/goodnight-taozi-5min/)（长成片未入库，本地可一键重建）

![花花四套程序化水彩背景融合验收](projects/huahua-studio/phase3_backgrounds_proof.png)

---

## 路线 ① & ② 视觉一览

| 路线 ①：阿橘 IP 科普解说（[成片 11.3 MB](projects/aju-sleep-v2/aju_sleep_v2_1080p.mp4)） | 路线 ②：绘本插画电影流（[`projects/star-postman-5min/`](projects/star-postman-5min/)） |
| :---: | :---: |
| ![阿橘解说封面](projects/aju-sleep-v2/cover_aju_1080p.png) | ![晚安绘本封面](projects/star-postman-5min/cover_taozi_5min.png) |

---

## 其他内置纯代码引擎

- **B9 · 逐笔白板手绘**：`scripts/b9_sketch_kit.py` + `scripts/b9_check_stroke_schedule.py` + `cjk_fonts.py`
- **B7 · 像素剧场**：`scripts/b7_pure_pixel_kit.py` + `scripts/b7_pixel_primitives.py`
- **B3 · 复古 CRT 电视**：`scripts/b3_crt_engine.py` / `scripts/b3-graphics.mjs`
- **B10 · 生活哲思风**：`scripts/b10_captions.py` + `examples/b10-window/`
- **B6 · Studio 62（3D 手绘 / WebGPU）**：`assets/b6/studio/` + `scripts/b6_author/`

---

## 快速开始（macOS Apple Silicon 实测）

```bash
# 1. 基础环境
brew install ffmpeg python@3.12

# 2. 安装 Node 与 Python 隔离依赖
npm install --omit=dev
python3.12 -m venv .venv
.venv/bin/pip install pillow numpy scipy resvg-py edge-tts

# 3. 安装路线 ② 本机离线生图引擎 mflux（Apple Silicon MLX，首次运行自动拉取 ~4.62 GB Q4 权重）
brew install uv
uv tool install mflux

# 4. 可选：拉取 890 个离线 CC0/CC-BY 音效与 BGM（约 248 MB）
chmod +x scripts/fetch-audio-library.sh
./scripts/fetch-audio-library.sh
```

### 按路线一键试跑

```bash
# 路线 ① · 阿橘 IP 科普解说（100% 纯代码矢量）
node scripts/edge-tts-narrate.mjs projects/aju-sleep-v2/script.json projects/aju-sleep-v2
node projects/aju-sleep-v2/render_aju_v2.mjs
node projects/aju-sleep-v2/mix_v2_ducked.mjs

# 路线 ② · 绘本插画电影流（本机 mflux FLUX.2 Klein 4B Q4 生图 → 2.5D 运镜混音）
.venv/bin/python scripts/mflux-plates.py projects/star-postman-5min/plates_mflux.json --dry-run
.venv/bin/python scripts/mflux-plates.py projects/star-postman-5min/plates_mflux.json --skip-existing --sheet plates_contact.png

# 路线 ③ · 花花 2D 水彩骨骼动画（先 4 秒预览分镜，再 4–6 核并行渲染 1080p）
.venv/bin/python projects/huahua-studio/test_character_pack.py
.venv/bin/python projects/huahua-studio/test_phase3_engine.py
.venv/bin/python projects/huahua-studio/story_runner.py \
  projects/huahua-studio/stories/phase3_demo.json \
  --preview projects/huahua-studio/phase3_preview.png \
  --output projects/huahua-studio/huahua_phase3_demo_1080p.mp4 --workers 4
```

> 离线配音与睡前黄金暖声配方（`Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit` `serena` + `atempo=0.80` 暖毡 EQ + `ForcedAligner`）详见 [`SKILL.md`](SKILL.md) 与 [`references/bedtime-story-recipe.md`](references/bedtime-story-recipe.md)。

---

## 许可与致谢

- 代码部分沿用 MIT 开源许可（参见 [LICENSE](LICENSE)，早期通用脚本框架参考 [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director) 并已彻底剥离所有外部付费 API 脚本与演示素材）。
- 离线配音采用 Apache-2.0 / MIT 开源生态（`mlx-audio` + Qwen3-TTS / Qwen3-ForcedAligner）。
- 音频元数据与署名见各项目目录 `CREDITS.md`（例如 `Meditation Impromptu 01` 为 Kevin MacLeod `CC-BY-4.0`，公开发布成片时请保留署名）。
