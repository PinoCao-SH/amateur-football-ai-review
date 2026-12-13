# amateur-football-ai-review

业余足球赛后 AI 复盘 Skill：从全场录像中自动视觉筛片，输出带战术画线的定格高光集锦、HTML 赛后战报与跑动趣味估算。

> **Amateur Football Post-Match AI Review Skill** — An agent-ready workflow (`SKILL.md`) for automated match highlight extraction, tactical freeze-frame telestration, TTS voiceover sync, and HTML/CSS post-match reports.

---

## v3.2.0 球队打法与动态讲解

先做[全场回合记录与反例对照](references/team-play.md)，再用[旁白分镜与队色画线](references/directing.md)讲清攻守双方的选择。附 [Python 渲染器](scripts/motion.py)，需人工关键帧、Pillow 和 FFmpeg。自动球权、回合数据库及跨场分析见分镜手册末尾规划。

## 效果预览

| 战术画线集锦 | 累计联赛总榜 | 赛后战报与简评 |
| :---: | :---: | :---: |
| ![战术画线集锦](assets/lines.png) | ![累计联赛总榜](assets/report.png) | ![赛后战报与简评](assets/reviews.png) |

---

## 准备素材

1. **全场或半场录像**：例如「热我」等场地固定机位原片。
2. **本场基础记录**：比分与进球时间点（可选：球友自己 2x 速标记的 5–10 个 `MM:SS 事件`）。

---

## 前置环境

- `Python 3.11+`
- `FFmpeg`（含 `ffprobe`）
- `Playwright` + Chrome / Chromium（用于 HTML/CSS 战报与封面渲染）
- `YOLO11 + ByteTrack` 或 `roboflow/sports`（用于球路与球员视觉追踪）
- `edge-tts`（用于中文旁白配音与时间戳导出）

---

## 使用方式

本仓库的核心是 [`SKILL.md`](SKILL.md)。它不绑定单一 AI 工具：

- **Codex / Claude Code / Antigravity**：将 `SKILL.md`、`references/` 和 `scripts/` 一起放入你的 Skills 目录，直接让 Agent 读取并配合本地录像路径执行。
- **其他大模型（包括国产大模型）**：八人制复盘时一并提供 references/ 下的文档。将 `SKILL.md` 全文作为系统提示词或任务规范发给支持代码/终端调用的 Agent，按 `01` 到 `07` 节顺序跑通即可。

---

## 热区图与离线分享

从清洗好的球员坐标生成热区 SVG 和统计 JSON，再将排版完成的五张 PNG 合并为单文件 HTML。详见[数据格式、出图规范和命令](references/heatmap-review.md)。脚本不含原视频检测与身份标注。

## 更新日志

- **v3.1.0**（2026-12-13）
  - 新增[热区统计与绘图](scripts/heatmap.py)、场内进攻方向标识、可见跑动估算与[离线图集](scripts/gallery.py)。


- **v3.0.0**（2026-12-13）
  - 增加[八人制复盘](references/tactics-8v8.md)、[传跑与越位](references/offside-timing.md)、边路破压与热区数据核查。按本场规则启用。此次为分析规范更新，未做实拍对照评测。

- **v2.4.1**（2026-12-12）
  - 增加小红书、抖音发布文案与话题建议，区分发布标题、封面和短标题，保留用户定稿，核实置顶及发布状态。

- **v2.4.0**（2026-12-12）
  - 支持指定单队、攻防主题和球员，按回合筛选、去重，注明个人统计的可见范围。
  - 增加动作与关键词对时、首帧画线、手机端粗细检查及局部返工验收。
  - 示例请求：「只分析蓝队防守，选三个不同问题。标出实际传球与跑位，列出关键动作和解说的时间差。」

- **v2.3.0**（2026-12-12）
  - 新增 `Layered_Reveal` 与 `Tactical_Triangle & Zone_Highlight`：支持分层定格（阵型→盯人→补位依次显现）、同队 3 人战术三角连线 + 对手封线卡位环、贴地透视半透明区域色块及局部放大窗。
  - 升级 `07. TACTICAL_ANALYSIS_CORE`：引入「拆球四步法」、5–8 人制小场实战原则（一人上/一人封/一人保、他插你接、这边吸远边开、倒三角分层），并明确专业球评口吻。

- **v2.2.1**（2026-12-11）
  - 升级战术画线为矢量抗锯齿渲染（废弃 OpenCV 原尺寸硬画，改用 SVG / Cairo 4x 超采样 + 双层透视光环 + 渐变透明箭头），定格期间增加 `20%–25%` 聚光暗角，恢复播放时 `0.2s` 统一淡出清除（严禁残留）。
  - 强化剪辑与交付门禁：单段开头最多裁 `1–2s` 死球以保留完整战术起手前摇；新增 `ffprobe` 音视频时长一致（差值 `≤ 0.1s`）与末尾非黑屏硬核验；新增 `1.8s` 极简暗调收尾卡（Outro）避免戛然而止。

- **v2.2.0**（2026-12-11）
  - 区分公域社媒版（抖音 / 小红书默认精简为 `45–60s`、精选 3–4 片段、无 BGM 便于平台配乐）与球友群完整版。
  - 升级 `03. COVER_FIRST_FRAME`：新增手机信息流缩略图排版规范（整体居中、主标题字宽占画面 `70%–75%`、半透明胶囊副标题）。
  - 升级 `05. BROADCAST_HUD & SPATIAL_OVERLAY`：明确顶部左右平衡与半透明字幕条减重规范、克制动效语法（画线描绘后保持显示 / 遮罩显现 / 轻微平滑推近）以及「圆形羽化高斯模糊」人脸肖像权保护（排除背景墙海报误检）。
  - 新增 `Privacy_Blur`：公开发布视频支持面部柔化/干净头部马赛克，过滤背景墙海报误检（`y2` 落草皮内 + `conf >= 0.45`）。
  - 细化 `Spatial_Annotations` 与 `BGM_Mix`：定格聚光暗角遮罩不透明度 `0.55–0.62`；人声解说配无人声纯音乐压低至 `10%–15%`。
  - 新增 `Safe_Area` 顶部余量要求（防小红书 3:4 信息流裁切贴边）及 `Heatmap_2D`（支持 180° 换边归一化统一进攻方向）。
- **v2.1.0**（2026-12-10）
  - 新增 `02. AUDIO_SUB_SYNC`：强制以 `edge-tts` 实际时间戳或单句 `ffprobe` 时长为唯一基准，禁止按字数估算，解决每段第一句字幕提前弹出问题。
  - 新增 `03. COVER_FIRST_FRAME`：禁止视频首帧黑屏起手，要求 `t=0.0s` 直接呈现完整封面，并明确 9:16 竖屏中央 3:4 安全区与导出前第 1 帧抽检。
  - 仓库正式以 `amateur-football-ai-review` 开源发布。

---

## 开源协议与署名

- **协议**：[CC BY-NC-SA 4.0](LICENSE)（署名-非商业性使用-相同方式共享）。个人球友免费拿去用；禁止未经授权用于商业售卖、付费课程打包或倒卖；二改或搬运请保留原作者署名。
- **作者**：**皮诺曹**（小红书 / 抖音同名：`皮诺曹`）
