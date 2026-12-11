---
name: amateur-football-ai-review
version: 2.3.0-release
architecture: Multi-Agent Sports CV + Broadcast Rendering Pipeline
runtime: Python 3.11+ | FFmpeg | Playwright | YOLO11 + ByteTrack | Edge-TTS
---
# AMATEUR-FOOTBALL-AI-REVIEW / 业余足球赛后 AI 复盘执行规范
## 01. PREFLIGHT_INIT（模式 / 选片 / 配音）
- **Mode_Router**：`league_mode` 接入 `league_standings.json`，累计积分 / 射手 / 助攻榜；`casual_mode` 跳过榜单，输出高光与简评。
- **Human-in-the-Loop**：优先用户 2x 速标记 5–10 个时间戳（`MM:SS 事件`）；自动选片须获授权。
- **Auto-CV**：`roboflow/sports + YOLO11-ByteTrack` 以 `2–3fps` 扫描球路 / 禁区；Top-20 缩略图交 VLM 二审，剔除死球 / 换人。
- **Duration_Heuristic**：球友群完整版参考 `30m→1m | 60m→2m | 90m→3m | 120m→4m`；**公域社媒版（抖音 / 小红书）默认精简为 `45–60s`（精选 3–4 个最强片段拼完播率）**，由用户 Confirm / Override。
- **TTS_Voice_Router & Audio_Mix**：仅用 `edge-tts`，禁用系统 `say`；用户选解说男声 `YunjianNeural` / 聊球男声 `YunxiNeural` / 活泼女声 `XiaoyiNeural`。公域社媒版默认**不加 BGM**（仅保留清晰人声 + 轻球场原声，发布时用平台音乐库配乐避版权）；球友群版可叠无版权轻音乐压在 `-18dB ~ -22dB`。

## 02. AUDIO_SUB_SYNC（字幕与解说严格同步）
- **Timestamp_Only**：唯一基准为 `edge-tts --write-subtitles` 实际时间戳，或单句音频 `ffprobe` 实测时长；严禁按字数估算。
- **First_Cue_Offset**：首句入点须叠加前摇、`xfade` 转场及 `adelay` 对应偏移；按实际起声定位，禁止在片段 `t=0` 提前弹字。
- **Clip_Sync_QA**：优先单段封装「画面 + 旁白 + 字幕」再拼接，防累计漂移；单段开头最多裁 `1–2s` 无效死球，保留完整起手战术动作；交付前必须用 `ffprobe` 核验 `video/audio duration` 差值 `≤ 0.1s`、抽取末尾前 1 秒确认无黑屏尾段，且首/中/尾段起声对齐误差 `≤ 0.15s`。

## 03. COVER_FIRST_FRAME（首帧即封面 · 禁止黑屏起手）
- **Frame_0**：`t=0.0s` 直接呈现完整封面，静止 `0.5–1.0s` 后平滑切入片头 / 正片；严禁纯黑首帧或从黑屏渐入。
- **Mobile_Typography**：采用「整体水平居中」布局，封面文字统一放在中间 16:9 球场画面的上方暗色区（不上下割裂）；主标题用粗体无衬线（如 PingFang SC Semibold），**字宽占画面 `70%–75%`** 确保手机信息流双列/三列缩略图一眼可读，用「·」替代「+」防符号错位；副标题做成极简半透明胶囊紧跟主标题下方。
- **Cover_Info**：主 / 副标题 + 比赛日期与时间 + 地点（公开按需脱敏）；有队徽则居中克制展示，无则省略，禁止占位图硬凑。
- **Safe_Area**：`9:16` 竖屏封面全部核心元素置于中央 `3:4` 安全区，顶部队徽与主副标题须留足顶部余量，避免在小红书 `3:4` 信息流裁切时贴边。
- **Export_QA**：`ffmpeg -i <video> -vframes 1 cover_check.png` 抽取第 1 帧；核对非黑屏、信息完整、无裁切后交付。

## 04. DEMO_GATE（渲染前质量门禁）
- `Pre-Render Gate`：5–10 张标注静帧（数量按用户要求，每模块 ≥1 张，含封面帧与人脸模糊抽检）+ `15s` 配音 / 定格画线 Demo。
- 用户 `Approve` 视觉、节奏与音色后再全量渲染；`Reject` 则迭代。

## 05. BROADCAST_HUD & SPATIAL_OVERLAY（转播视觉层）
- **Freeze_Frame & Layered_Reveal**：爆点定格 `2–3s`，后留 `3–5s` 演完动作，禁止中途硬切；单次定格只讲一个核心问题，将阵型→盯人→补位拆成 `2–3` 层依次显现，严禁同屏塞满。
- **Tactical_Triangle & Zone_Highlight**：支持同队 `3` 人透视圆环 + 直线连出战术三角（结构连线不代表真实传球）及对手对比色封线卡位环；支持贴地透视半透明多边形高亮肋部/两线之间/弱侧空当（保持草地可见）；支持保留全景参照的局部放大窗（不遮挡球路）；字幕与箭头不争夺同一区域。
- **Spatial_Annotations**：废弃 OpenCV 原尺寸硬画，统一用 `SVG + Playwright`（或 Cairo / 4x 超采样）渲染带 Alpha 通道的矢量叠加层；脚下锚点采用双层透视光环（柔光外圈 + `2.5px` 细腻亮边）+ 渐变透明实线球路/虚线跑位（一体圆角箭头 + 轻地面投影）；定格期间背景压暗 `55%–62%`（聚光暗角遮罩不透明度 `0.55–0.62`）突出战术区。
- **Layout_Balance & Subtitles**：顶部左右平衡（左上队徽+队名、右上半透明片段角标如 `01｜一脚出球`，水平对齐）；底部字幕单行 `≤ 14–16` 字，纯白字 + 黑色 `45%–55%` 半透明圆角底条（禁用纯黑实心块），固定在 3:4 安全区下沿。
- **Motion_Grammar（克制动效）**：战术画线沿轨迹 `0.35–0.5s` 描绘并在**定格期间**保持显示，定格结束恢复播放时，暗角与所有圈、线须在 `0.2s` 内统一淡出清除（严禁在动态画面残留）；标题与角标用 `0.3s` 遮罩平滑显现（无弹跳）；关键定格做 `1.05x–1.10x` 轻微平滑推近；片段间用 `0.25–0.35s` 干净硬切或极短叠化，禁用花哨转场。
- **Privacy_Blur（肖像权保护）**：公开发布严禁生硬方块马赛克，统一改用「圆形羽化高斯模糊」覆盖球场内清晰人脸（如宽度 `≥ 18px` 或推镜近景），同时排除场边背景墙与广告牌海报防误检。
- **Outro & Club_Branding**：末段演完后以 `0.3s` 叠化切入约 `1.8s` 极简暗调收尾卡（3:4 安全区内居中展示队徽与引导语，音频自然渐弱），避免戛然而止；有透明队徽 PNG 可按需合成片头，仍须遵守 `COVER_FIRST_FRAME`。
## 06. REPORT_RENDERER & TELEMETRY（战报 / 数据护栏）
- **Headless_Renderer**：`HTML/CSS + Playwright` 输出 1080px 战报，禁用 Pillow 硬绘排版；`#0B192C→#060D17` + 金色 `#F5C451`。
- **Report_Layout**：紧凑横向积分表 + 并排射手 / 助攻榜；球队按「标签 / 进攻 / 防守 / 1 条建议」口语点评。
- **Distance**：`Homography` 透视估算跑动距离，显式注明「趣味预估，仅供参考」。
- **Heatmap_2D**：支持基于视觉追踪 + `Homography` 输出球队级/个人级 `2D` 球场热区图；轮转换边比赛对换边半场坐标做 `180°` 中心对称翻转（`x' = L - x, y' = W - y`）统一进攻方向，标注「进攻方向 →」及「视觉追踪趣味估算，仅供参考」。

## 07. TACTICAL_ANALYSIS_CORE（专业内核 / 大白话输出）
- **Offense**：`Build-Up` 出球角度 / `Half-Space` 肋部 / `Weak-Side Switch` 弱侧转移 / `Third-Man Run` 撞墙与第三人前插。
- **Defense & Transition**：`Pressing Trigger` 上抢 / `Cover Shadow` 封线 / `Rest-Defense` 退防与边中协防。
- **Storytelling_Order（拆球四步法）**：① 暂停全景先定站位与职责 → ② 标 `2–3` 名关键球员与触发点（谁先动、带走谁、打开哪块空间）→ ③ 画 `1` 条线路或一块空当（区分「实际发生」与「备选如果」，同时评估收益与丢球代价）→ ④ 播放结果验证（必要时二遍回放看无球者）。
- **Small_Sided_Principles（5–8 人制小场核心）**：压迫「一人上、一人封、一人保」；进攻「他插、你接」（不重复挤通道、回做找第三人）；转移「这边吸、远边开」；终结「一人冲门、一人等回切」（倒三角分层）；区分「第二点」与「第二空当」，预留后方保护，无越位小场不照搬造越位。
- **Commentator_Tone（专业球评口吻）**：严禁过土碎口语（如“往里挪两步”）与教科书官话，用准确好懂的足球表达（封锁内线、防守层次、封线角度、肋部斜塞、弱侧内收、倒三角回切）讲透因果；先肯定正确配合，再给 `1` 条下场可落地的调整。
