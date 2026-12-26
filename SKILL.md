---
name: local-story-studio
description: "零 API 成本、中文优先的本地动画与绘本视频工坊：并列支持阿橘矢量科普、绘本插画电影流、花花 2D 水彩骨骼+程序化场景引擎，以及白板/像素/CRT/3D手绘引擎与离线 Qwen3-TTS 1.7B 强制对齐配音管线。"
---

# Local Story Studio（零付费 API · 中文优先本地动画工坊）

**0 付费生图 API、0 视频模型账单、0 订阅锁定**，内置三大原创动画/绘本路线与多套纯代码引擎，共享同一套离线中文配音、词级对齐、字体与混音底座。

## 三大原创动画路线（按用途选择）

| 路线 | 入口模块 | 依赖栈 | 适用场景 |
| :--- | :--- | :--- | :--- |
| **① 阿橘矢量骨骼引擎** | `assets/ip/a_ju.mjs` + `projects/aju-sleep-v2/` | Node 22 + `@napi-rs/canvas` + FFmpeg | 知识科普、心理、商业、快节奏口播日更 |
| **② 绘本插画电影流** | `scripts/mflux-plates.py` + `projects/star-postman-5min/render_5min.mjs` + `apply_cal_t80.py` + `mix_5min.mjs` | `mflux` (`uv tool`) + Node 22 + Python 3.12 + FFmpeg | 高审美静态绘本、睡前故事、情绪短片（**已实现 100% 本地生图闭环**） |
| **③ 花花 2D 水彩骨骼 + 程序化场景引擎** | `projects/huahua-studio/story_runner.py` + `engine/` + `characters/huahua/` | Python 3.12 + NumPy/SciPy/Pillow/`resvg-py` + FFmpeg | 带真实中文 8 口型、肢体表演与可复用多场景的系列 IP 动画 |

### 路线 ②（绘本插画电影流 · 本机 `mflux` 全离线生图）
- **安装**：`uv tool install mflux`（命令位于 `~/.local/bin/mflux-generate-flux2` / `mflux-generate-flux2-edit`），模型 `mflux-community/flux2-klein-4b-mflux-q4`（磁盘约 `4.62 GB`，Apple M5 16GB 实测峰值 MLX 内存 **`4.55 GB`、`0 swaps`**，单张 `1344×752` 4 步耗时 `48–61s`）。
- **零外部图闭环**：新角色先用 `mode: "t2i"`（`mflux-generate-flux2`）本机文生定妆照，再用 `mode: "edit"`（`mflux-generate-flux2-edit --image-paths ...`）批量出多场景/双角色一致绘本底图。
- **批量运行**：`.venv/bin/python scripts/mflux-plates.py projects/star-postman-5min/plates_mflux.json --skip-existing --sheet plates_contact.png`（需在可访问 Metal GPU 的非沙盒环境运行；`FLUX.2` 禁止传 `--negative-prompt`，宽高保持 `16` 的倍数如 `1344×752`）。

### 路线 ③（花花水彩引擎）核心工作流
1. **固定角色资产包**：`projects/huahua-studio/characters/huahua/manifest.json`（64 张分层 RGBA，站姿分体 `0.00px` 肚子牵连、趴卧预变形锁脸 `0.17px`、3/4 真转头、蜷睡呼吸）。
2. **纯代码参数化水彩场景与故事配角**：`engine/watercolor_stage.py`（`cozy_bedroom` / `moonlit_garden` / `cloud_sea` / `lotus_pond` + 2.5D 视差 + `bg_zoom`）与 `engine/story_props.py`（飞行星光、小云朵、门廊小兔子、荷叶小青蛙、月亮船、床头枕被），换 `seed` 跨故事无限复用。
3. **声明式分镜与两段式渲染**：
   - 先跑 `--preview out.png`（4–7 秒出全片分镜总览图确认构图与剧情匹配）；
   - 确认后跑 `--output out.mp4 --workers 6`（利用午夜暗场转场实现多核并行渲染与 `ffmpeg` 拼接）。
   - 回归测试：`.venv/bin/python projects/huahua-studio/test_character_pack.py` 与 `test_phase3_engine.py`。

## 其他纯代码零成本引擎

| 风格 | 引擎脚本 | 依赖 | 适合题材 |
| :--- | :--- | :--- | :--- |
| **B9 · 逐笔白板手绘** | `scripts/b9_sketch_kit.py` + `scripts/b9_check_stroke_schedule.py` + `cjk_fonts.py` | Python 3.12 + Pillow + FFmpeg | 知识科普、概念拆解、白板推演 |
| **B7 · 像素剧场** | `scripts/b7_pure_pixel_kit.py` + `scripts/b7_pixel_primitives.py` + `scripts/b7_reflective_ending.py` | Python 3.12 + Pillow + FFmpeg | 反转短故事、生活寓言、选择博弈 |
| **B3 · 复古 CRT 电视** | `scripts/b3_crt_engine.py`（横屏）/ `scripts/b3-graphics.mjs`（横竖屏） | Python/Node + Pillow/Canvas + FFmpeg | 冷知识、都市怪谈、深夜播报风 |
| **B10 · 生活哲思风** | `scripts/b10_captions.py` + `examples/b10-window/` | Python 3.12 + Pillow + NumPy + SciPy + FFmpeg | 无旁白/轻旁白情绪短片、习惯养成 |
| **B6 · Studio 62（3D 手绘）** | `assets/b6/studio/` + `scripts/b6_author/` | Python 3.12 + `wgpu 0.33.0` + `resvg-py 0.5.0`（Apple M5 Metal 已实测） | 运镜感强、空间纵深明显的卡通故事 |

## 默认配音与工具链（中文优先）

- **Python 环境**：主渲染用 `.venv/bin/python`（Python 3.12）；离线 MLX TTS 用 `.venv-tts/bin/python`。
- **100% 离线可商用配音（推荐）**：
  - `.venv-tts/bin/python scripts/qwen3-tts-narrate.py script.json out_dir --model mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit --speaker serena`
  - **注意**：`0.6B` 模型会静默丢弃 `instruct`，精细情绪/睡前故事务必用 `1.7B-CustomVoice-8bit` + `Qwen3-ForcedAligner-0.6B-8bit`，并在 Metal GPU 可用环境下运行。
- **免下载在线备选**：`node scripts/edge-tts-narrate.mjs script.json out_dir`（默认 `zh-CN-YunxiNeural`）。
- **中文字体**：调用 `cjk_fonts.py`（`hand`=翩翩体、`marker`=手札体、`round`=圆体 `Yuanti SC`、`sans`=苹方）。
- **离线音效与 BGM**：`assets/b-audio-library/`（拉取脚本 `./scripts/fetch-audio-library.sh`；发布含 CC-BY 音频的成片时保留对应 `CREDITS.md` 署名）。

## 参考配方

- `references/bedtime-story-recipe.md`（儿童睡前故事已锁定配方：`serena` + `atempo=0.80` 暖毡 EQ、`140 字/分钟`、`Meditation Impromptu 01` + `ylmir-rain` 混音、暗灯收尾）
- `references/youtube-title-formats.md`（30 套高点击标题结构）
