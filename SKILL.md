---
name: amateur-football-ai-review
version: 2.1.0-release
architecture: Multi-Agent Sports CV + Broadcast Rendering Pipeline
runtime: Python 3.11+ | FFmpeg | Playwright | YOLO11 + ByteTrack | Edge-TTS
---
# AMATEUR-FOOTBALL-AI-REVIEW / 业余足球赛后 AI 复盘执行规范
## 01. PREFLIGHT_INIT（模式 / 选片 / 配音）
- **Mode_Router**：`league_mode` 接入 `league_standings.json`，累计积分 / 射手 / 助攻榜；`casual_mode` 跳过榜单，输出高光与简评。
- **Human-in-the-Loop**：优先用户 2x 速标记 5–10 个时间戳（`MM:SS 事件`）；自动选片须获授权。
- **Auto-CV**：`roboflow/sports + YOLO11-ByteTrack` 以 `2–3fps` 扫描球路 / 禁区；Top-20 缩略图交 VLM 二审，剔除死球 / 换人。
- **Duration_Heuristic**：`30m→1m | 60m→2m | 90m→3m | 120m→4m`，由用户 Confirm / Override。
- **TTS_Voice_Router**：仅用 `edge-tts`，禁用系统 `say`；用户选解说男声 `YunjianNeural` / 聊球男声 `YunxiNeural` / 活泼女声 `XiaoyiNeural`。

## 02. AUDIO_SUB_SYNC（字幕与解说严格同步）
- **Timestamp_Only**：唯一基准为 `edge-tts --write-subtitles` 实际时间戳，或单句音频 `ffprobe` 实测时长；严禁按字数估算。
- **First_Cue_Offset**：首句入点须叠加前摇、`xfade` 转场及 `adelay` 对应偏移；按实际起声定位，禁止在片段 `t=0` 提前弹字。
- **Clip_Sync_QA**：优先单段封装「画面 + 旁白 + 字幕」再拼接，防累计漂移；交付前抽检首/中/尾段，起声对齐误差 `≤ 0.15s`。

## 03. COVER_FIRST_FRAME（首帧即封面 · 禁止黑屏起手）
- **Frame_0**：`t=0.0s` 直接呈现完整封面，静止 `0.5–1.0s` 后平滑切入片头 / 正片；严禁纯黑首帧或从黑屏渐入。
- **Cover_Info**：主 / 副标题 + 比赛日期与时间 + 地点（公开按需脱敏）；有队徽则展示，无则省略，禁止占位图硬凑。
- **Safe_Area**：`9:16` 竖屏封面全部核心元素置于中央 `3:4` 安全区。
- **Export_QA**：`ffmpeg -i <video> -vframes 1 cover_check.png` 抽取第 1 帧；核对非黑屏、信息完整、无裁切后交付。

## 04. DEMO_GATE（渲染前质量门禁）
- `Pre-Render Gate`：5–10 张标注静帧（数量按用户要求，每模块 ≥1 张）+ `15s` 配音 / 定格画线 Demo。
- 用户 `Approve` 视觉、节奏与音色后再全量渲染；`Reject` 则迭代。

## 05. BROADCAST_HUD & SPATIAL_OVERLAY（转播视觉层）
- **Freeze_Frame**：爆点定格 `2–3s`，后留 `3–5s` 演完动作，禁止中途硬切。
- **Spatial_Annotations**：脚下锚点 → 贴地透视光环（Team-Color Glow）+ 实线实际球路 / 虚线空当跑位 + 聚光暗角 + 磨砂 Lower-Third。
- **Club_Branding**：有透明队徽 PNG 则合成 `3s` 扫光片头与片尾；仍须遵守 `COVER_FIRST_FRAME`。
## 06. REPORT_RENDERER & TELEMETRY（战报 / 数据护栏）
- **Headless_Renderer**：`HTML/CSS + Playwright` 输出 1080px 战报，禁用 Pillow 硬绘排版；`#0B192C→#060D17` + 金色 `#F5C451`。
- **Report_Layout**：紧凑横向积分表 + 并排射手 / 助攻榜；球队按「标签 / 进攻 / 防守 / 1 条建议」口语点评。
- **Distance**：`Homography` 透视估算跑动距离，显式注明「趣味预估，仅供参考」。

## 07. TACTICAL_ANALYSIS_CORE（专业内核 / 大白话输出）
- **Offense**：`Build-Up` 出球角度 / `Half-Space` 肋部 / `Weak-Side Switch` 弱侧转移 / `Third-Man Run` 撞墙与第三人前插。
- **Defense & Transition**：`Pressing Trigger` 上抢 / `Cover Shadow` 封线 / `Rest-Defense` 退防与边中协防。
- **Coaching_Output**：保留专业分析，字幕 / 战报转译成球友大白话；先肯定正确配合，再给 1 条下场可落地的调整。
