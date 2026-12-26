# 睡前故事黄金配方（语速 · 音色 · 混音 · 画面）

> 基于一次 6 分 33 秒中文儿童睡前故事（`916 字` / `35 句`）多轮实测与人耳 A/B 试听后锁定的可复用标准。

---

## 1. 核心结论：别靠 `instruct` 硬赌“慢速”

### 已实锤的模型陷阱
- `mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit`（`config.json` 中 `"tts_model_size": "0b6"`）在 `mlx_audio/tts/models/qwen3_tts/qwen3_tts.py:2216-2218` 中写死了 **`if tts_model_size == "0b6": instruct = None`**，会**静默丢弃所有 `instruct` 提示词**。
- **`Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit`**（磁盘约 `2.4 GB`，16GB M5 可流畅运行，加载后卸载再跑 Aligner）才真正支持 `instruct`，但**没有原生 `speed=` 硬参数**：
  - 强写“非常非常慢 / 一字一顿” → 句内纯发音语速跌到 `1.9–2.6 字/秒`，元音硬拉导致句子散架；
  - 写“像轻声聊天 / 不要拖慢” → 句内纯发音语速冲到 `4.2–4.6 字/秒`（`253–274 字/分钟`），音高起伏变宽，显得过于活泼；
  - 逐句切换不同 `instruct` → 跨句语速在 `2.27–5.03 字/秒` 之间乱跳。

### 正确做法：先自然连贯合成，再做保调变速 + 暖毡 EQ
1. **统一单一 `instruct`**（所有叙述句完全一致）：
   ```text
   用温柔温暖、自然流畅的妈妈讲睡前故事语气，声音柔和清晰，语速稳定连贯，像轻声聊天一样舒服
   ```
   仅在“晚安啦……呼——”副歌与末句使用轻柔晚安 `instruct`（保留 `"呼——"` 的自然叹气尾音）。
2. **用 `scripts/qwen3-tts-narrate.py` 的自动语速闸门重试**（防极快/极慢异常句，同时每句独立随机种 + `-54 dB` 柔尾保护）：
   ```bash
   .venv-tts/bin/python scripts/qwen3-tts-narrate.py script.json out_dir \
     --model mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit \
     --speaker serena \
     --cps-min 2.85 --cps-max 4.05 --max-retries 4 --seed 5001
   ```
   副歌句在 `script.json` 内单独设 `"cpsMin": 2.0, "cpsMax": 3.15`。
3. **锁定获胜后处理滤镜（`cal_s1_t80` 标准链）**：
   ```text
   atempo=0.80,equalizer=f=220:t=q:w=1.2:g=1.5,equalizer=f=3600:t=q:w=1.0:g=-2.5
   ```
   - `atempo=0.80`：借鉴 `SWivid/F5-TTS` (`story.toml` `speed=0.8`)，整体温和降速 20%，**不变调、不拉散元音、连贯感最佳**。
   - `220 Hz +1.5 dB`：增加柔和胸腔温暖度。
   - `3600 Hz -2.5 dB`：压低活泼明亮的齿音与高频锋利感。
4. **用 `apply_cal_t80.py` 无损重映射时间轴**：按新音频实际采样长度比例重算 `words.json` / `captions.json` / `shots` / `rms.json`（实测 `916 → 916` 逐字零丢字、字幕零漂移）。

---

## 2. 黄金语速与留白参数（实测对比表）

| 指标 | 太散（V1） | 太活泼（V2） | **锁定标准（`0.80×` 暖毡版）** |
|---|---|---|---|
| **句内干声语速** | `1.34–2.14` | `2.95–4.19`（句内 `3.9–4.6`） | **`2.02–3.37 字/秒`（均值 `2.67`）** |
| **全片含留白综合语速** | `1.7 字/秒` | `2.9 字/秒`（`174 字/分`） | **`2.33 字/秒`（`140 字/分钟`）** |
| **句间留白曲线** | `1.1–3.0s` | `0.65–1.5s` | **第 1–3 镜 `0.95s`（副歌 `1.25s`）→ 第 4–6 镜 `1.10s`（副歌 `1.55s`）→ 第 7 镜 `1.45s` → 第 8 镜 `1.85–2.20s`** |
| **开篇 / 收尾静音** | `1.4s / 8.0s` | `1.2s / 7.5s` | **`1.4s / 8.5s`** |
| **响度目标 (`ebur128`)** | — | `-18.5 LUFS` | **`I: -18.5 LUFS` / `LRA: 3.6 LU` / `Peak: ≤ -2.0 dBFS`** |

> 行业参照：中文儿童睡前故事综合含停顿 **`120–140 字/分钟`** 最易入眠（Calm / CBeebies 英文对应 `110–130 WPM`）；5 分钟对应自然流畅稿约 `720–760 字`，6 分半对应 `~916 字`。

---

## 3. 音色选型备忘（`Qwen3-TTS-1.7B-CustomVoice-8bit`）

在同一段开篇 + `0.80×` 暖毡 EQ 下实测对比 4 位女声：
- **`serena`（最终拍板 · 最稳妥首选）**：标准普通话、自然亲切；原声略偏年轻清亮，**经 `atempo=0.80` + 暖毡 EQ 处理后听感最连贯自然、最耐听**。
- **`vivian`**：声线更低沉成熟、厚实温润，无尖锐感，适合想换更“稳重妈妈音”的系列剧集。
- **`sohee`**：极软糯的贴耳 ASMR 轻语质感，但原生偏韩语系柔软口音，中文轻柔度高。
- **`ono_anna`**：偏动漫少女感且默认语速更快，不推荐用于哄睡。
- 进阶备选：若需要全新定制嗓音，可用 `mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit`（约 `2.4 GB`）用自然语言捏造专属晚安女声。

---

## 4. 催眠配乐与画面配合要点

- **音乐**：项目内置 `assets/b-audio-library/` 的 31 首 BGM 中**没有真正的助眠摇篮曲**（`bgm-morning` 偏明亮晨间风）。睡前故事优先使用真实声学独奏钢琴，例如 **`Meditation Impromptu 01`**（Kevin MacLeod，`CC-BY-4.0`，`ISRC: USUAN1100163`，`212.8s`），用 `10s acrossfade` 无缝衔接覆盖 `~6.5` 分钟；**不要暴力挖空 `300Hz–3kHz` 中频**，只需轻量动态闪避（`threshold=0.03:ratio=2.8:attack=120:release=850`）保留钢琴温暖感。
- **环境底噪**：立体声相位错开 `ylmir-rain/1.ogg` + `3.ogg`（`CC0-1.0`，`27s/45s` 长循环，`lowpass=f=3600`, `volume=0.042`）；避免使用 `5.65s` 单声道 `cat_purrsleepy_loop.wav`（长时间循环有机械重复感）。
- **人声润色**：`highpass=f=85,lowpass=f=11000,acompressor=threshold=-32dB:ratio=2.4:attack=35:release=340:makeup=2.5`（低阈值托住耳语尾音）。
- **视觉与字幕**：
  - 优先同画风手绘水粉/彩铅 `16:9` 插画 + `@napi-rs/canvas` `24fps`（`preset fast`）柔光动效（Ken Burns 极缓推拉、星尘/萤火虫、灯火呼吸、`2.2s` 慢速叠化）。
  - **不要用厚黑粗框矢量角色硬贴在无描边水彩背景上**（贴纸违和感强）。
  - 底部改用羽化渐变暗角 + 柔米色字幕（不用刺眼亮黄框）；**最后 95 秒画面平滑变暗约 `36%`，最后 2–3 句隐去字幕**，仅留安静呼吸环与渐隐收尾。
- **合规提醒**：公开发布时保留 `CREDITS.md` 中 `Meditation Impromptu 01` 的 `CC-BY-4.0` 署名。

---

## 5. 可直接复用的脚本与流程
- **本地零 API 绘本底图生成（已实测闭环）**：`scripts/mflux-plates.py` + `uv tool install mflux`（`flux2-klein-4b-mflux-q4`，磁盘 `4.62 GB`，Apple M5 16GB 峰值 MLX 内存 `4.55 GB`、`0 swaps`，`1344×752` 4 步约 `48–61s/张`；支持单/双角色多参考图锁定，注意提示词里对关键单件物品写 `only one single ...` 防重复生成，且 `FLUX.2` 不支持 `--negative-prompt`）。示例配置见 `projects/star-postman-5min/plates_mflux.json`。
- `scripts/qwen3-tts-narrate.py`（支持 `--model` / `--trim-db` / `--cps-min` / `--cps-max` / `--max-retries` / 逐句独立种子与连续性 `qc` 报告）
- `apply_cal_t80.py` 参考逻辑（本地私人项目内实现）：对每条 `tts_qwen3/line_XX.wav` 施加上述 `atempo=0.80` + 暖毡 EQ 滤镜，按渐增留白曲线拼接 `48kHz` `narration.wav`，并按实际时长比例重算 `words.json` / `captions.json` / `shots` / `rms.json`
- 渲染与混音：`@napi-rs/canvas` `24fps` 2.5D 绘本动效 + 最后 `95s` 渐变暗灯 + 无字幕收尾；FFmpeg `10s acrossfade` 拼接钢琴曲 + 立体声 `ylmir-rain` + `-18.5 LUFS` 哄睡响度
