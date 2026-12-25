# Stickman Free Studio（阿橘 IP · 零付费 API 中文动画工坊）

> **0 付费生图 API · 0 视频模型账单 · 0 赞助商引导**  
> 基于 [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director)（MIT）剥离重构的轻量化本地动画工坊：保留纯代码渲染核心与中文字体/混音管线，新增原创参数化 IP 角色 **「阿橘 · A-Ju」** 与 Skia 2D 动画管线，开箱即用生成 **1080p 中文配音 + 逐字高亮字幕 + 侧链闪避混音** 短视频。

![阿橘解说 16:9 封面](projects/aju-sleep-v2/cover_aju_1080p.png)

## 原创 IP：「阿橘 · A-Ju」

摆脱单线火柴人，全部由 [`assets/ip/a_ju.mjs`](assets/ip/a_ju.mjs) 在 `@napi-rs/canvas`（Skia 2D）中纯代码绘制——**零生图 API、无限分辨率、角色零漂移**：

- **标志轮廓**：焦糖橘罗纹针织冷帽（物理晃动毛球 + 缺口猫耳）、琥珀金圆框大眼镜（支持红光警报雷达反射）、鼠尾草绿连帽衫 + 金扣抽绳、暖棕墨线 + 三阶赛璐璐体积光影。
- **动态表演**：7 套表情预设（`awake` / `sleepy` / `panic` / `thinking` / `calm` / `sleeping` / `happy`）、5 套站姿、周期性眨眼包络、30fps 音频 RMS 口型驱动、凹陷软枕头专属卧床绑定 `drawAJuInBed`。

![阿橘 IP 设定卡](projects/aju-sleep-v2/aju_model_sheet.png)

## v1 火柴人 vs v2 原创 IP 实测对比

| 维度 | v1 白板火柴人（`zh-mvp-demo`） | v2 阿橘 IP（`aju-sleep-v2`） |
| :--- | :--- | :--- |
| 渲染引擎 | Python PIL 单笔白板 (`b9_sketch_kit.py`) | Node `@napi-rs/canvas` (Skia 2D) |
| 成品视频 | [zh_mvp_b9_1080p.mp4](projects/zh-mvp-demo/zh_mvp_b9_1080p.mp4)（0.85 MB） | [aju_sleep_v2_1080p.mp4](projects/aju-sleep-v2/aju_sleep_v2_1080p.mp4)（11.28 MB） |
| 画质与音质 | 1920×1080 · 30 fps · 固定 BGM 增益 | 1920×1080 · 30 fps · 侧链闪避 `-16.4 LUFS` / `-1.5 dBFS` / `48 kHz` |
| 字幕 | 底部静态手写体 | 磨砂胶囊 + **53 个真实中文词级时间戳金色逐字高亮** |
| API 成本 | **$0.00** | **$0.00** |

| 深夜卧室（23:59 翻表） | 羊皮纸 KPI 考核（印章撞击） |
| :---: | :---: |
| ![Scene 1](projects/aju-sleep-v2/qc_frames/v2_1_s1_1.2s.png) | ![Scene 2](projects/aju-sleep-v2/qc_frames/v2_3_s2_9.7s.png) |
| **绯红警报控制室（EKG 加速）** | **月夜呼吸场（真实软枕安睡）** |
| ![Scene 3](projects/aju-sleep-v2/qc_frames/v2_4_s3_12.1s.png) | ![Scene 4](projects/aju-sleep-v2/qc_frames/v2_5_s4_20.2s.png) |

## 内置引擎（全部纯代码 · 零生图 API）

- **IP 插画解说（推荐）**：`assets/ip/a_ju.mjs` + `@napi-rs/canvas`
- **B9 · 逐笔白板手绘**：`scripts/b9_sketch_kit.py` + `scripts/b9_check_stroke_schedule.py` + `cjk_fonts.py`
- **B7 · 像素剧场**：`scripts/b7_pure_pixel_kit.py` + `scripts/b7_pixel_primitives.py`
- **B3 · 复古 CRT 电视**：`scripts/b3_crt_engine.py` / `scripts/b3-graphics.mjs`
- **B10 · 生活哲思风**：`scripts/b10_captions.py` + `examples/b10-window/`
- **B6 · Studio 62（3D 手绘 / WebGPU）**：`assets/b6/studio/` + `scripts/b6_author/`（已在 Apple M5 Metal 验证）

## 与上游仓库的差异（已物理剥离）

- 已删除：`scripts/apimart-image.mjs`、`scripts/openspeaker-tts.mjs`、`scripts/gemini-media.mjs`、`scripts/b4-lock-region.mjs`、所有赞助商/返佣引导文档及 ~900 MB 演示视频。
- 已修改：`scripts/edge-tts-narrate.mjs` 默认切换为中文 `zh-CN-YunxiNeural`、自动无空格拼接中文并优先使用 `.venv/bin/python`；`scripts/b-style-check.mjs` 移除失效路径。
- 本仓为轻仓模式（不含 248 MB 离线音频二进制与预编译 `.dylib`），按需通过下方脚本拉取/编译。

## 快速开始（macOS Apple Silicon 实测）

```bash
# 1. 基础环境
brew install ffmpeg python@3.12

# 2. 安装 Node 与 Python 隔离依赖
npm install --omit=dev
python3.12 -m venv .venv
.venv/bin/pip install pillow numpy scipy edge-tts
# 可选：启用 B6 Studio 62 (WebGPU 3D 手绘) 并本机编译动态库
# .venv/bin/pip install -r assets/b6/studio/requirements.txt
# .venv/bin/python assets/b6/studio/build.py

# 3. 拉取 890 个离线 CC0/CC-BY 音效与 BGM（约 248 MB）
chmod +x scripts/fetch-audio-library.sh
./scripts/fetch-audio-library.sh

# 4. 跑阿橘 IP 示范工程（合成中文配音 → 渲染 1080p → 侧链闪避混音）
node scripts/edge-tts-narrate.mjs projects/aju-sleep-v2/script.json projects/aju-sleep-v2
node projects/aju-sleep-v2/render_aju_v2.mjs
node projects/aju-sleep-v2/mix_v2_ducked.mjs
```

> 详见 [`SKILL.md`](SKILL.md)。中文渲染优先使用 macOS 系统字体（`HanziPen SC` / `Yuanti SC` / `PingFang SC`）；若在 Linux/Windows 上运行，请在 `cjk_fonts.py` 与渲染脚本中替换为本地开源中文字体（如思源黑体 / 霞鹜文楷）。

## 许可与致谢

- 代码部分保留上游 [MIT License](LICENSE)（Copyright (c) 2026 Stickman Video Director contributors，上游仓库：[doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director)）。
- 字体 `assets/fonts/` 采用 **SIL Open Font License 1.1**（拉丁/西里尔/越南文，不含 CJK）。
- 音频元数据与证据留存于 `assets/b-audio-library/`（825 个 `CC0-1.0`、59 个 `CC-BY-4.0`、6 个 `CC-BY-3.0`）。公开发布使用了 CC-BY 音乐/音效的成片时，请附带导出目录中的 `CREDITS.md` 署名（参见 [projects/aju-sleep-v2/audio/CREDITS.md](projects/aju-sleep-v2/audio/CREDITS.md)）。
- **配音说明**：`edge-tts` 调用微软 Edge 非官方在线朗读接口（免 Key 免费，无 SLA 保证）；若用于长期稳定商用矩阵，建议接入本地开源 TTS（如 Kokoro-82M / 开源中文 TTS + `faster-whisper`）。
