# Agora · 自学操作系统 — UI 设计方案 V1

> 产品设计文档（无实现代码）。以「可直接作为实现依据」为标准：组件名、布局尺寸、数据字段映射、API 需求均给出。
> 数据契约基于当前后端 `agora/server.py` + `agora/steward.py` + `agora/kernel/framework.py` 实测核对（2025-08 代码基线）。

---

## 0. 现状盘点与缺口清单（设计的输入）

### 0.1 现有页面与契约

| 页面 | 现状 | 问题 |
|---|---|---|
| `Home.vue` | hero + 房间卡（域名/状态/阶段号）+ 模板卡（icon/域名/描述/按钮） | 房间卡信息密度低；模板未传达领域差异（interaction_mode / knowledge_structure / progression_model） |
| `Learn.vue` | 三栏：左 260px 知识框架 / 中对话流 / 右 220px 学习状态 | 见下 |

### 0.2 已确认的 UI 缺口（基于代码实测）

1. **工具徽章空白 Bug**：`Learn.vue` L114 读 `m.result`，但后端（`steward.py` L239）下发的是 `m.tool_result` —— 徽章永远空白。
2. **方法论框架不可见**：`learn_step` 响应里的 `framework` 只含轨迹（`recommended_stage / deviation_applied / deviation_target / deviations`）；而阶段协议（`StageProtocol`：推荐动作/成功信号/允许偏离）、领域指南（`DomainGuide`：`teaching_notes / progression_notes`）、学习者状态（`LearnerState`：掌握度/访问次数）只在 `framework.py` 内部组装并**注入模型提示词**，前端拿不到 —— 这正是「OS 方法论」的差异化资产，UI 却完全看不到。
3. **模型思考不可见**：`speak` 消息携带 `reasoning` 字段，前端未消费。
4. **interaction_mode 未消费**：`current_node.interaction_mode` 声明了 `text/code_sandbox/whiteboard/video_comment/voice`，前端无任何表现。
5. **node_visits 未消费**：`room.node_visits`（interleaved 轮转依据）在左栏无展示。
6. **WebSocket 未用**：`/ws/{room_id}` 存在，但前端走 REST 轮询（影响「思考中」实时性）。

### 0.3 数据契约速查（本方案所有映射的依据）

```
learn_step / start_learning 响应（start_learning 无 messages / framework）：
├─ messages[]            { role: architect|coach|companion|user|system,
│                          content, type: speak|tool_call,
│                          tool?, tool_result?      ← 仅 tool_call
│                          reasoning?               ← 仅 speak（模型思考草稿）
│                          stage? }
├─ room                  { id, domain, status, current_stage, current_learning_stage,
│                          retry_count, node_visits[], bkt_scores{}, created_at, updated_at }
├─ state_machine         { current: concept|example|guided_hint|guided_decompose|guided_path|summary,
│                          retry_count, description }
├─ current_node          { stage, fixed_content, interaction_mode, keywords[], objectives[] }
├─ total_stages / current_stage_index
├─ bkt                   { total_points, mastered, overall_mastery,
│                          points: { keyword: { p_mastered, history_len } } }
└─ framework             { recommended_stage, deviation_applied, deviation_target,
                           deviations: [{ agent, reason, target }] }   ← 仅轨迹，无协议详情
```

新 API 需求（详见 §4.5 / §5.3）：
- `GET /api/rooms/{room_id}/framework`（协议/指南/学习者状态/偏离历史全量）
- `learn_step` 响应的 `framework` 字段扩展为增量携带协议详情（一步刷新右栏，免二次请求）
- `GET /api/rooms` 每项附加 `bkt_overview / progress_pct / current_node_name`（Home 房间卡直接消费）

---

## 1. 体验定位与设计原则

### 1.1 一句话体验主张

> **「看得见的自学操作系统」—— 每个学习方法论动作都可见、可解释、可复盘；对话是主界面，框架是仪表盘。**

### 1.2 双面性定位

| 用户 | 心智模型 | UI 承诺 |
|---|---|---|
| 小白 | 「能听懂人话的魔法私教」 | 打开即对话，不用理解任何方法论也能顺畅学；框架信息默认折叠、绝不打扰 |
| 极客 | 「可拆解的自学内核」 | 方法论协议、BKT 数字、偏离记录全部可展开审计；模型行为可追溯 |

两者的桥梁是**渐进披露（Progressive Disclosure）**：同一套数据，默认只呈现「现在该做什么 / 做得怎么样」，一键展开「为什么这样做 / 系统内部发生了什么」。

### 1.3 设计原则（6 条）

1. **对话是主界面，框架是副驾驶（Dialogue-first）**。中栏对话永远最大、永远最先完成渲染；左右面板是「车窗外的仪表盘」，可折叠、可隐藏，缺了它们对话依然成立。
2. **方法论可见，但不高频打扰（Visible, not noisy）**。阶段协议、领域指南默认折叠；偏离记录默认折叠为计数徽章；「展开」是主动动作，永远不弹窗强推。
3. **状态永远可回答三个问题（Where am I?）**：我在哪（节点/阶段进度）、现在学什么（目标/资料）、我掌握了吗（BKT 掌握度）。任何时刻扫一眼侧栏都能答出这三问。
4. **温暖来自语气与节奏，不来自装饰（Warmth by tone, not garnish）**。深色克制底色 + 语义色点缀；emoji 只允许出现在学伴消息与阶段徽章；动效 ≤300ms、无弹跳。
5. **每个模型动作都可追溯（Auditable agents）**。判分、偏离、检索都有落点：批改卡片、偏离徽章、资料角标；原始 JSON 仅极客模式可见。
6. **冷启动零认知成本（Zero onboarding）**。新用户第一条消息在 5 分钟内发出；「开始学习」按钮即创建 + 进入，无中间弹窗。

---

## 2. 视觉方向

### 2.1 风格决策：Linear 式 Dark SaaS 为基座 + Home 局部 Bento + 保留蓝紫品牌双色

**理由（为什么适合「学习方法论操作系统」）**：

- **操作系统/内核的心智契合**：Linear、Vercel、Cursor 等「工具型操作系统」产品都是近黑画布 + 高信息密度。Agora 卖的是「可拆解的方法论」，需要开发者工具级的精密感与可信度 —— 这正是 dark-saas 的领域。
- **长时间专注**：近黑低饱和画布比浅色界面更聚焦对话内容、比纯黑更透气护眼；学习会话动辄 30-60 分钟，这是硬需求。
- **信息层级靠表面色而非阴影**：三层面板 + 折叠区块需要大量「次级区域」，dark-saas 的表面阶梯（surface-1→3）天然胜任，且避免玻璃拟态在长时间阅读下的视觉噪音。
- **Home 走廊用 bento 网格**：模板广场本质是「功能网格展示」，bento 的大小卡节奏能自然传达 5 个领域的差异（大卡=推荐/进行中，小卡=其他模板），与 Linear 式基座同源（都是 Apple 式克制）。
- **不选 glassmorphism**：毛玻璃在信息密集面板上会降低可读性、与「精密内核」气质冲突。
- **不选纯 apple-minimal**：留白导向的营销感，信息密度撑不起三栏工作台。
- **保留蓝紫渐变**：`#60a5fa → #a78bfa` 是现有品牌记忆点，收敛为「品牌渐变」专用（hero 标题、进度条、当前节点高亮），全站其余强调收敛为单一主色。

### 2.2 色板（重构现有蓝紫绿橙 → 有角色的 token 体系）

```css
/* 基座（继承现有深色，校正为带蓝调的近黑，非纯黑） */
--bg-canvas:    #0b0e14;   /* 页面底 —— 比纯黑透气 */
--surface-1:    #11141c;   /* 卡片 / 面板 */
--surface-2:    #161a24;   /* 分组 / 浮层 */
--surface-3:    #1b202b;   /* 悬停态 */
--hairline:     #232936;   /* 1px 分隔线 */
--hairline-strong: #2e3644;

/* 文字三级 */
--ink:          #e8ecf4;   /* 主文字 */
--ink-muted:    #a6adbb;   /* 次级 */
--ink-subtle:   #6e7686;   /* 弱化 / 说明 */
--ink-tertiary: #525a6a;   /* 占位 */

/* 品牌双色（保留）—— 仅限：hero 标题渐变、进度条渐变、当前节点高亮、主 CTA 渐变底 */
--brand-blue:   #60a5fa;
--brand-violet: #a78bfa;
/* 全站唯一实心强调色（按钮 / 焦点环 / 选中态） */
--accent:       #60a5fa;
--accent-hover: #7cb3fb;

/* 语义色（保留现有） */
--success:      #34d399;   /* 掌握 / 通过 / 正确 */
--warning:      #f59e0b;   /* 重试 / 风险 / 偏离 */
--danger:       #f87171;   /* 错误 / 失败 */

/* 领域指纹色（低饱和，仅用于 Home 卡片与 Learn 左栏节点区） */
--dom-python:   #34d399;   /* 代码 */
--dom-calculus: #60a5fa;   /* 数学 */
--dom-english:  #f59e0b;   /* 口语 */
--dom-physics:  #22d3ee;   /* 物理 */
--dom-writing:  #a78bfa;   /* 写作 */
```

**色域隔离约束（防撞色）**：角色色（主教蓝/助教绿/学伴橙）**只**出现在对话流与右栏面板头；领域指纹色**只**出现在 Home 卡片与 Learn 左栏节点区。两者语义不同（「谁在说话」vs「这个房间属于哪个领域」），分区使用即无冲突。

### 2.3 字体（中文界面）

- 中文栈：`-apple-system, "PingFang SC", "HarmonyOS Sans SC", "MiSans", "Noto Sans SC", "Microsoft YaHei", sans-serif`。**不引入 webfont**（中文子集体积大，系统栈在各平台渲染已足够好，代价=零）。
- 数字/等宽：`"JetBrains Mono", "SF Mono", ui-monospace, monospace`，13px —— 用于 BKT 数值、进度计数、工具 JSON、API 端点（「内核感」的关键细节）。
- 标题：600 字重 + `letter-spacing: -0.01em`；正文 13–14px / 1.6；标签 11–12px。

### 2.4 圆角 / 阴影 / 动效基调

- 圆角：卡片 12px、控件 8px、徽章 6px（统一 `--radius-*` token，全站一致）。
- 阴影：**只**用于浮层（抽屉/弹层）：`0 8px 24px rgba(0,0,0,.45)`；卡片层级靠表面色，不用阴影。
- 动效：过渡 150–250ms `ease`；进度条/掌握度变化 400ms `cubic-bezier(.22,.61,.36,1)`；消息入场 120ms fade + 4px 上移；无弹跳、无缩放狂欢。
- 明暗模式：**本期只做深色**（产品气质即深色）；token 体系按 CSS 变量组织，浅色留作 roadmap（不阻塞）。

---

## 3. 信息架构

### 3.1 页面地图

```
AppShell（56px 顶栏：Logo · 当前房间域名 · 返回走廊 · 方法论开关 · 关于）
│
├─ /                       Home 走廊（进入点 / 回来继续学的锚点）
│    ├─ 状态概览条（进行中 N 间 · 已掌握 M 个知识点 · 总学习回合）
│    ├─ 我的房间（房间卡网格，按 updated_at 倒序，进行中优先）
│    └─ 领域模板广场（bento 网格，5 蓝图 + 每卡领域差异徽章）
│
└─ /learn/:roomId          Learn 学习空间（唯一主工作页，三栏可折叠）
     ├─ 左 280px  知识框架 · 学习者状态（节点进度 / 当前节点 / 阶段轨 / BKT）
     ├─ 中 1fr    对话流（多 Agent 回合 + 工具卡片 + 输入区）
     └─ 右 300px  方法论控制台（阶段协议 / 领域指南 / 偏离 feed / 房间状态）
```

**决策：不加独立「Room 概览页」**。理由：Agora 的持续性价值（越用越高效）靠 Learn 内的实时进度感知 + Home 房间卡即可闭环；独立概览页增加一次跳转成本，且当前数据量（单房间）撑不起一个页面。**roadmap**：当出现「跨房间掌握度曲线 / 偏离统计周报」需求时，加 `/learn/:roomId/overview`（复盘页），位置在 Learn 左栏「查看学习复盘」入口 —— 本期不建。

### 3.2 导航结构

- 顶栏全局存在（56px）：左 = Logo + 房间域名（Learn 时）/「想学什么」副标（Home 时）；中 = 空（保持专注）；右 = 方法论开关（全局偏好）+ 返回走廊（Learn 时）。
- Learn 内无二级导航；面板折叠状态按房间持久化（localStorage `agora.panels.{roomId}`）。

### 3.3 用户主流程

```
① 进入 Home → ② 模板广场选领域 → 点「开始学习」→ ③ 创建即进入 Learn（无中间弹窗）
④ startLearn 载入 → 欢迎回合（主教自我介绍 + 领域概览 + 第一问）→ ⑤ 对话循环：
   用户输入 → 思考中指示 → Agent 消息流（含批改/偏离卡片）→ 右侧状态刷新
⑥ 节点完成（SUMMARY）→ 左栏节点轨前进（interleaved 显示轮转复现）→ ⑦ 全部完成 → 完成横幅
⑧ 离开回来 → Home 房间卡「继续学习」→ 回到同一节点（状态持久化于 room.json）
```

---

## 4. Learn 学习页详细设计（重点）

### 4.1 布局方案：保留三栏骨架，重构为「可折叠三栏 + 断点抽屉」

**决策**：三栏骨架的信息架构是对的（知识框架 | 对话 | 状态），保留；但 260/220px 的旧宽度与信息密度不足，重构为：

```
桌面 ≥1440px：  grid-template-columns: 280px minmax(0,1fr) 300px
1024–1439px：   左栏开；右栏折叠为「方法论」按钮（顶栏右缘），点击出右侧抽屉
768–1023px：    左右皆折叠，抽屉从右滑入（覆盖式，半透明遮罩）
<768px：        单栏对话；左右面板变底部抽屉（可上滑，带 grabber 把手）
```

- 面板折叠：每栏头部右侧一个 24px chevron 按钮；折叠后该栏宽度收为 0（对话区全宽），状态持久化。
- 中栏永远是 flex 列：`消息流(flex:1, overflow-y:auto) + 输入区(固定)`。

### 4.2 三栏布局线框图（桌面）

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ AppShell 56px: ◆ Agora · 微积分入门                      [方法论▾][← 走廊]  │
├───────────────┬──────────────────────────────────────────┬──────────────────┤
│ 左 280px       │ 中 对话流（1fr）                          │ 右 300px          │
│ 知识框架·状态  │                                          │ 方法论控制台       │
│ ┌───────────┐ │  ┌────────────────────────────────────┐  │ ┌──────────────┐ │
│ │● 微积分入门│ │  │ 【回合 3】                          │  │ │ ▶ 当前阶段协议 │ │
│ │[白板推演]  │ │  │ ┌────────────────────────────────┐ │  │ │   你做我评·提示 │ │
│ ├───────────┤ │  │ │[主教] 概念讲解  stage:concept    │ │  │ │   推荐动作(3)  │ │
│ │ 节点进度轨 │ │  │ │ 我们先建立直觉：极限是"趋近"...   │ │  │ │   ▸ 成功信号   │ │
│ │  ●─●─○     │ │  │ └────────────────────────────────┘ │  │ ├──────────────┤ │
│ │  2/3 访问  │ │  │ ┌────────────────────────────────┐ │  │ │ ▶ 领域指南     │ │
│ ├───────────┤ │  │ │[你] 趋近就是越来越近吗？          │ │  │ │   层垒式·线性  │ │
│ │ ▣ 当前节点 │ │  │ └────────────────────────────────┘ │  │ │   ▸ 教学要点   │ │
│ │ 导数入门   │ │  │ ╔═ 批改卡片 ═════════════════════╗ │  │ ├──────────────┤ │
│ │  ☑目标×2   │ │  │ ║ ✅ 部分正确 · 掌握度 +0.12     ║ │  │ │ ⚠ 偏离记录 ×1 │ │
│ │  📖 资料   │ │  │ ║   缺: ε-δ 严格定义  [详情▸]    ║ │  │ │ ▸ 1 分钟前:    │ │
│ ├───────────┤ │  │ ╚════════════════════════════════╝ │  │ │   助教→回到例题 │ │
│ │ 阶段六段轨 │ │  │ ┌────────────────────────────────┐ │  │ ├──────────────┤ │
│ │ ①─②─③─④─⑤ │ │  │ [助教] 你做我评·提示              │ │  │ │ ● 学习中      │ │
│ │    ↺回退×1 │ │  │ 好，先看缺的那一步：什么是"严格"？ │ │  │ │ 重试 1/3       │ │
│ │ (概念讲解) │ │  │ └────────────────────────────────┘ │  │ │ [BKT 掌握环]  │ │
│ ├───────────┤ │  │ ┌────────────────────────────────┐ │  │ │  62%          │ │
│ │ BKT 掌握度 │ │  │ [学伴] 别急，这一步卡住很正常 🌱  │ │  │ │ 极限 .62 趋近 │ │
│ │  ◔ 62%     │ │  │ └────────────────────────────────┘ │  │ │  .55 变化率 .8 │ │
│ │ 极限 ▓▓▓░  │ │  └────────────────────────────────────┘  │ └──────────────┘ │
│ └───────────┘ │  ┌────────────────────────────────────┐  │                  │
│               │  │ ⏳ Agora 正在思考… ●●● (助教评估中)  │  │                  │
│               │  └────────────────────────────────────┘  │                  │
│               │  ┌────────────────────────────────────┐  │                  │
│               │  │ [输入你的回答…]           [发送]    │  │                  │
│               │  └────────────────────────────────────┘  │                  │
└───────────────┴──────────────────────────────────────────┴──────────────────┘
```

### 4.3 左栏 280px「知识框架 · 学习者状态」

自上而下 5 个区块（均为 `CollapsibleSection`）：

| 区块 | 内容 | 数据来源（现有字段） | 交互 |
|---|---|---|---|
| ① 房间头 | 领域色点 + 域名 + interaction_mode 徽章 | `room.domain`, `current_node.interaction_mode` | — |
| ② 节点进度轨 | 横向圆点轨（`total_stages` 个点），当前节点放大高亮；节点下小字显示访问次数；interleaved 时显示「↻ 轮转复习」角标 | `current_stage_index`, `total_stages`, `room.node_visits`, `room.current_learning_stage` | 点击已访问节点 = 仅查看（roadmap：跳转） |
| ③ 当前节点卡 | 节点名 + objectives（☑ 列表）+ fixed_content（📖 推荐资料，卡片内弱化呈现） | `current_node` | — |
| ④ 教学阶段六段轨 | 六段点轨（概念讲解→总结）+ 当前段高亮 + `state_machine.description`；回退发生时显示「↺ 回到例题复习 ×1」橙色徽章（保留本会话） | `state_machine`, `room.retry_count` | — |
| ⑤ BKT 知识点 | 总掌握度环（SVG ring，`overall_mastery`）+ 每个 keyword 一行 mini 进度条（`points.{kw}.p_mastered`）+ 0.85 阈值虚线 + 遗忘风险标记 | `bkt.points`, `bkt.overall_mastery`, `room.node_visits` | 条 hover 显示 history_len |

**遗忘风险规则（纯前端判定，M1 先行）**：`p_mastered < 0.5 且 所属节点访问次数 < 2` → 该 keyword 行加橙色小点「⚠」；hover 文案「访问少 + 掌握低，有遗忘风险」。对 interleaved 领域（英语口语）意义最大。

### 4.4 中栏：对话流升级（本方案核心之一）

#### 4.4.1 多 Agent 视觉区分

每条消息 = 一行消息卡片，结构统一：

```
┌─ [◧ 主教] 概念讲解 · stage:concept ────────── 12:03  [···] ┐
│ 我们先建立直觉：极限描述的是"趋近"的过程……                  │
└────────────────────────────────────────────────────────────┘
```

- **角色标识**：圆形色点 + 角色名 + 职能短标签（主教·策展讲解 / 助教·苏格拉底引导 / 学伴·情绪陪伴），一次会话首条消息显示完整标签，其后折叠为色点 + 名。
- **角色色**（保留现有，规范为 token）：主教 `--brand-blue`、助教 `--success`、学伴 `--warning`、用户 `--brand-violet`（右对齐）、系统 `--ink-subtle`。
- **消息卡样式**：左 3px 角色色边 + surface-1 底；学伴消息圆角更大（14px）、允许 emoji；用户消息右对齐、紫底 8% 填充。
- **stage 徽章**：消息尾部可选显示所属教学阶段（数据源 `m.stage`，M1 后端补全 speak 消息 stage 字段 —— 见 §4.5）。

#### 4.4.2 工具调用可见化（哪些展示、以什么形式）

决策原则：**影响学习结果的工具调用必须可见（判分、偏离）；纯内部动作默认隐藏（检索），结果有意义时以角标形式出现。** 工具原始 JSON 一律默认折叠，极客模式（右栏「方法论」开关 = 完整视图）可展开。

| 工具 | 展示形式 | 内容 | 数据字段 |
|---|---|---|---|
| `evaluate_answer` | **批改卡片**（回合内紧跟用户消息之后，特殊位置） | 结论行：✅/⚠️/❌ + 一句话（来自 `hint`）+ 掌握度变化（`correctness ≥0.6` 绿 / 否则橙）；展开行：`found / missing` 概念 chips + 原始 JSON | `tool`, `tool_result.correctness/found/missing/hint` |
| `report_deviation` | **偏离徽章**（回合尾部 + 右栏 feed 同步） | 「⚠ 助教偏离默认流程 → 回到例题示范」+ 原因截断（`reason` 30 字，hover 全显） | `tool_result` / `framework.deviations` |
| `search_knowledge` | **资料角标**：折叠为「📎 资料已检索」附加到下一条 speak 消息右上角 | 不展示内容（内部动作） | `tool` |
| 其他/未知工具 | 折叠为工具名徽章（极客可展开 JSON） | 工具名 | `tool` |

#### 4.4.3 模型「思考中」状态

- **M1（REST 版）**：发送后输入区禁用，消息流底部出现 `ThinkingIndicator`：
  - 文案「Agora 正在思考…」+ 呼吸动效点；后端 `bus.run_turn()` 结束前无中间态，仅一个整体指示。
  - 进阶：后端在 step 响应中带上回合内 Agent 执行摘要（`framework.stage_protocol` 已能提示「当前阶段是 X」，前端可显示「助教正在评估你的回答」类上下文文案 —— 由 `recommended_stage` + 上一条用户消息推导）。
- **M2（WebSocket 版）**：接入 `/ws/{room_id}`，新增事件 `{type:"agent_status", agents:{architect:"thinking", coach:"idle", companion:"idle"}}`，`ThinkingIndicator` 渲染三 Agent 状态灯（主教思考中 / 助教待命 / 学伴待命），真实还原事件总线协作。
- **reasoning 处理**：`speak.reasoning` 默认隐藏（避免剧透教学意图 + 信息过载）；消息卡右上「···」菜单 → 「查看模型思考草稿」（标注「模型内部草稿，仅供参考」）；极客模式常显入口。

#### 4.4.4 回合分组

每个 `learn_step` 的多条消息包成一个**回合**：回合分隔条「── 第 N 轮 ──」，工具卡片（批改/偏离）作为回合内附属元素左缩进 16px、小字号。用户消息进入下一回合开头。

### 4.5 右栏 300px「方法论控制台」（新增面板 —— 本方案的核心新增）

> 数据现状：`framework` 轨迹已有；**协议/指南/学习者状态详情前端拿不到** → 需要 §4.5.4 的新 API。

#### 4.5.1 面板结构（自上而下）

```
┌──────────────────────────────┐
│ ▓ 方法论控制台          [简单▾]│ ← 视图切换：完整/简洁（默认完整，折叠态）
├──────────────────────────────┤
│ ▶ 当前阶段协议                │ ← StageProtocolCard
│   你做我评·提示  (guided_hint)│
│   推荐动作                    │
│   • 先调用 evaluate_answer…   │
│   • 只给 1-2 句简短提示…      │
│   ▸ 成功信号(2)   ▸ 允许偏离(2)│
├──────────────────────────────┤
│ ▶ 领域指南                    │ ← DomainGuideCard
│   层垒式结构 · 线性推进        │
│   ▸ 教学要点(3)  ▸ 推进策略(2) │
├──────────────────────────────┤
│ ⚠ 偏离记录 ×1          [查看▸] │ ← DeviationFeed（折叠=计数徽章）
│   1 分钟前 · 助教              │
│   偏离 → 回到例题示范          │
│   「学习者前置知识薄弱，需复习」│
├──────────────────────────────┤
│ ● 学习中 · 重试 1/3   [← 走廊] │ ← RoomStatusBar
└──────────────────────────────┘
```

#### 4.5.2 区块职责与数据映射

| 区块 | 内容 | 数据来源 |
|---|---|---|
| 当前阶段协议 | 阶段中文名 + 英文 key 徽章；推荐动作列表（默认展开全部 ≤4 条）；成功信号（折叠）；允许偏离情形（折叠） | 新增：`stage_protocol.{label, recommended_actions, success_signals, allowed_deviations}` |
| 领域指南 | `knowledge_structure` + `progression_model` 中文人话标签；教学要点 / 推进策略各折叠展示 | 新增：`domain_guide.{knowledge_structure, progression_model, teaching_notes, progression_notes}` |
| 偏离记录 feed | 计数徽章（`deviations` 长度，0 时显示「✓ 本轮遵循方法论流程」）；展开为列表：每条 = agent 色点 + 相对时间 + target 中文 + reason；hover 显示完整 reason | `framework.deviations`（现有）+ 新 API 的 `deviation_history` |
| 房间状态 | status（● 学习中 / ✅ 已完成）+ 重试 `retry_count/max_retries` + 返回走廊 | `room.status`, `state_machine.retry_count`, 蓝图 `guardrails.max_retries`（新 API 提供） |

**target 中文映射表（UI 常量，前后端共用语义）**：`reteach_concept→回到概念讲解`、`reteach_example→回到例题示范`、`advance→提前推进`、`stay→停留在当前阶段`、`null→遵循默认流程`。

**视图切换**：「完整 / 简洁」两态。简洁 = 只留「房间状态 + 偏离计数」（小白默认也不强制 —— 默认完整但协议/指南全折叠，因此两者观感接近；开关主要给「只想聊天」的用户）。

#### 4.5.3 布局细节

- 右栏 300px；协议卡、指南卡、偏离区之间 hairline 分隔。
- 折叠区块统一 `CollapsibleSection`：头部 12px 字重 600 + chevron；展开动画 200ms。
- 协议卡推荐动作条目：`•` 前缀、13px、行高 1.6，允许换行。

#### 4.5.4 新增 API 需求规格

**① 新增 `GET /api/rooms/{room_id}/framework`** —— 全量框架详情（页面首次进入、刷新时用）：

```jsonc
{
  "success": true,
  "framework": {
    "stage_protocol": {
      "stage": "guided_hint",
      "label": "你做我评·提示",
      "recommended_actions": ["先调用 evaluate_answer 评估回答…", "…"],
      "success_signals": ["学习者说出关键下一步", "…"],
      "allowed_deviations": ["学习者连续失败 ≥2 次…", "…"]
    },
    "domain_guide": {
      "knowledge_structure": "layered",
      "progression_model": "linear",
      "teaching_notes": ["层垒式结构：知识严格前置依赖…", "…"],
      "progression_notes": ["线性推进：掌握当前才解锁下一个…", "…"]
    },
    "learner": {
      "node_index": 1, "total_nodes": 3, "node_stage": "导数入门",
      "learning_stage": "guided_hint", "retry_count": 1, "max_retries": 3,
      "mastery": { "导数": 0.62, "切线": 0.55 },
      "visits": [1, 1, 0]
    },
    "deviation_history": [
      { "agent": "coach", "reason": "学习者前置知识薄弱", "target": "reteach_example" }
    ]
  }
}
```

实现提示：后端在 `steward.py` 复用 `build_framework_context()`（`framework.py` L287），将其各字段序列化即可，**零新逻辑**。

**② 扩展 `learn_step` / `start_learning` 响应的 `framework` 字段**（增量携带，右栏一步刷新，免二次请求）：

```jsonc
// learn_step 返回的 framework 由当前 4 字段扩展为：
"framework": {
  "recommended_stage": "guided_hint",        // 现有
  "deviation_applied": true,                 // 现有
  "deviation_target": "reteach_example",     // 现有
  "deviations": [ /* 现有 */ ],
  "stage_protocol": { /* 同上 ① */ },
  "domain_guide": { /* 同上 ① */ },
  "learner": { /* 同上 ① */ }
}
```

（`start_learning` 同理补 `stage_protocol/domain_guide/learner`。）

**③ 消息 stage 补全**（可选小改）：`steward.py` 组装 speak 消息时带上 `action.stage`（Action 已有 stage 上下文），前端即可在消息卡尾部渲染 stage 徽章。

### 4.6 进度感知的视觉层级（L1→L3 从粗到细）

| 层级 | 载体 | 位置 | 视觉 |
|---|---|---|---|
| L1 节点进度 | 节点进度轨（圆点） | 左栏② | 8px 圆点，当前节点 12px + 蓝紫渐变填充；访问次数小字 |
| L2 阶段进度 | 六段阶段轨 | 左栏④ | 6px 短线 + 连接线；当前段 brand 色；回退橙色「↺」徽章 |
| L3 BKT 掌握度 | 掌握度环 + 知识点条 | 左栏⑤ / Home 卡 | 环 36px 环形；条 4px；0.85 阈值虚线 `--warning` |

三者联动：任何一层前进都带 400ms 动画；掌握度环百分比数字用等宽字体。

### 4.7 空状态 / 加载态 / 错误态

| 场景 | 设计 |
|---|---|
| Learn 首进（无消息） | `startLearn` 返回后，由后端注入欢迎回合（主教自我介绍 + 领域概览 + 第一个问题）→ 无「空对话」状态 |
| 进入加载 | 骨架屏：左栏 3 个灰块 + 对话区 2 条消息占位 + 右栏 2 个灰块（`SkeletonLoader`，呼吸动画）；顶部「正在载入你的学习空间…」 |
| 回合等待 | `ThinkingIndicator`（§4.4.3） |
| 网络错误 | 回合内错误卡（danger 色边）+「重试」按钮（重发上一条输入）；不丢输入框内容 |
| API error（房间不存在/蓝图损坏） | 全屏错误态 + 「返回走廊」按钮；`success:false` 时展示 `error` 文案 |
| 房间已完成 | 输入区禁用 + 完成横幅（「🎉 你已完成本房间全部阶段」）+「返回走廊」CTA |
| Home 无房间 | 「创建你的第一间房」引导卡（bento 大卡，含 3 步示意：选领域→开始对话→看掌握度） |

---

## 5. Home 走廊页设计

### 5.1 页面结构线框图

```
┌──────────────────────────────────────────────────────────────────────────┐
│ AppShell: ◆ Agora · 自学操作系统                          [方法论▾]       │
├──────────────────────────────────────────────────────────────────────────┤
│  想学什么？                                           ╭──────────────╮   │
│  选一个领域，Agora 为你构建专属学习空间                │ 进行中 2 ·    │   │
│                                                      │ 已掌握 7 知识点│   │
│  ┌──────────────────────────────┐   ┌──────────────┐ ╰──────────────╯   │
│  │ 你的房间（大卡，优先进行中）   │   │              │                    │
│  │ [绿] Python 编程入门          │   │ [蓝] 微积分   │                    │
│  │ ● 学习中 · 第 2/4 节点        │   │ ✅ 已完成     │                    │
│  │ ▓▓▓▓▓▓░░ 函数与模块 58%       │   │ 掌握度 92%    │                    │
│  │ ◔ 58%  2 小时前    [继续学习] │   │ 3 天前        │                    │
│  └──────────────────────────────┘   └──────────────┘                    │
│                                                                         │
│  领域模板                                                               │
│  ┌───────────────┬───────────────┬───────────────┬───────────────┐      │
│  │ [🐍] Python    │ [📐] 微积分   │ [🗣] 英语口语 │ [⚛] 物理      │      │
│  │ 编程入门       │ 入门          │ 入门          │ 力学基础       │      │
│  │ 从零到实战     │ 极限→导数→积分│ 开口说英语    │ 牛顿定律出发   │      │
│  │ 💻代码沙盒     │ ✏️白板推演     │ 🎙语音对话    │ ✏️白板推演      │      │
│  │ 螺旋式·交替    │ 层垒式·线性   │ 浸泡式·交替   │ 层垒式·线性    │      │
│  │ 4 节点         │ 3 节点        │ 3 节点        │ 3 节点         │      │
│  │ [开始学习]     │ [开始学习]    │ [开始学习]    │ [开始学习]     │      │
│  └───────────────┴───────────────┴───────────────┴───────────────┘      │
└──────────────────────────────────────────────────────────────────────────┘
```

### 5.2 模板卡片：如何传达领域差异

每张 `TemplateCard` 包含四层信息（数据源：`listTemplates` 返回的原始蓝图字段）：

| 元素 | 内容 | 数据字段 |
|---|---|---|
| 领域指纹 | 领域色图标块（emoji 保留，加色底）+ 域名 + 描述 | `_id → 领域色`，`domain`, `description` |
| 交互模态徽章 | `interaction_mode` → 中文徽章：`text→💬文字对话`、`code_sandbox→💻代码沙盒`、`whiteboard→✏️白板推演`、`video_comment→🎬视频讲解`、`voice→🎙语音对话` | `pedagogy_flow[0].interaction_mode`（首个节点） |
| 方法论标签 | `knowledge_structure→层垒式/叙事网/螺旋式/浸泡式` + `progression_model→线性推进/交替复现/迭代重做/网状跳转` | `knowledge_structure`, `progression_model` |
| 规模 | 「N 节点」 | `pedagogy_flow.length` |

**卡片布局**：bento 风格（每卡独立色块，网格 `repeat(auto-fill, minmax(240px,1fr))`）；hover 上浮 2px + 边框提亮；「开始学习」按钮 = 创建即进入（保持现有行为，零摩擦）。

### 5.3 房间卡片：信息密度

| 元素 | 内容 | 数据字段（现有/新增） |
|---|---|---|
| 状态 | ● 学习中 / ✅ 已完成 / ⏸ 已暂停（语义色徽章） | `room.status`（现有） |
| 节点进度 | 进度条 + 「第 x/y 节点 · 当前节点名」 | `current_stage`, `total_stages`（新：`progress_pct`、`current_node_name`） |
| 掌握度 | 36px 掌握度环 | 新：`bkt_overview.{overall_mastery, mastered, total_points}` |
| 最近学习 | 相对时间（2 小时前 / 3 天前） | `updated_at`（现有，前端相对化） |
| CTA | 进行中 →「继续学习」；已完成 →「回顾」 | — |

**新增 API**：`GET /api/rooms` 每项附加 `{ bkt_overview, progress_pct, current_node_name }`（后端在 `steward.list_rooms()` 里基于 `room.bkt_scores` 与 blueprint 计算，**前端零计算**）。实现提示：`bkt_scores` 均值即 overall_mastery；`current_node_name` = `pedagogy_flow[room.current_stage].stage`。

### 5.4 创建流程

点「开始学习」→ `createRoom` → 成功直接 `router.push(/learn/:id)`；失败 → 卡片内联错误提示（红色小字，替代 `alert()`）。**不加确认弹窗**（零摩擦原则）；「了解这个领域」入口（卡片右上「⋯」→ 弹出 blueprint 详情 modal，roadmap）。

---

## 6. 组件清单与实现建议

### 6.1 组件树与职责

```
web/src/
├─ App.vue                    顶栏外壳（改：56px AppHeader）
├─ pages/
│  ├─ Home.vue                （改：瘦身为组合编排，逻辑抽到组件）
│  └─ Learn.vue               （改：瘦身为三栏编排 + 状态管理，面板抽到组件）
├─ components/
│  ├─ layout/
│  │  ├─ AppHeader.vue        全局顶栏：Logo/域名/方法论开关/返回走廊
│  │  └─ PanelFrame.vue       面板外壳：标题+折叠把手+滚动体（左右栏共用）
│  ├─ common/
│  │  ├─ Badge.vue            props: tone(blue|violet|green|orange|red|neutral), size
│  │  ├─ CollapsibleSection.vue props: title, defaultOpen, badge?（右栏协议/指南/偏离共用）
│  │  ├─ MasteryRing.vue      props: value(0-1), size=36, showLabel; 0.85 阈值虚线
│  │  ├─ SkeletonLoader.vue   骨架屏（variant: panel|chat|row）
│  │  ├─ EmptyState.vue       props: icon, title, desc, action?
│  │  └─ ErrorState.vue       props: message, retry?, back?
│  ├─ home/
│  │  ├─ RoomCard.vue         props: roomSummary{bkt_overview, progress_pct, current_node_name}
│  │  └─ TemplateCard.vue     props: template, creating
│  ├─ learn/
│  │  ├─ left/
│  │  │  ├─ NodeProgressRail.vue props: total, current, visits[]
│  │  │  ├─ NodeInfoCard.vue     props: node{stage,fixed_content,objectives,interaction_mode}
│  │  │  ├─ StageStepper.vue     props: sm{current,retry_count,description}, maxRetries
│  │  │  └─ BktPanel.vue         props: bkt{points,overall_mastery}, visits, keywords
│  │  ├─ chat/
│  │  │  ├─ ChatStream.vue       props: turns[], thinking{active,agents?}; 滚动管理在此
│  │  │  ├─ MessageBubble.vue    props: msg{role,content,stage,reasoning}, showReasoning
│  │  │  ├─ TurnDivider.vue      props: index
│  │  │  ├─ ToolCallCard.vue     props: tc{tool,tool_result,content}, mode(simple|expert)
│  │  │  ├─ ThinkingIndicator.vue props: agents?: {architect?,coach?,companion?}
│  │  │  └─ ChatInput.vue        v-model, props: disabled, sending
│  │  └─ right/
│  │     ├─ MethodologyPanel.vue props: framework{...}, viewMode; 视图切换+组装
│  │     ├─ StageProtocolCard.vue props: sp{label,recommended_actions,success_signals,allowed_deviations}
│  │     ├─ DomainGuideCard.vue  props: dg{knowledge_structure,progression_model,teaching_notes,progression_notes}
│  │     ├─ DeviationFeed.vue    props: deviations[], maxRetries
│  │     └─ RoomStatusBar.vue    props: room, sm, maxRetries
```

### 6.2 文件级改动清单

| 动作 | 文件 | 说明 |
|---|---|---|
| 改 | `web/src/api.ts` | ① `StepResult.framework` 类型扩展（§4.5.4 ②）；② 新增 `getFramework(roomId)`；③ `Message` 类型 `tool_result` 字段修正（现有类型声明里是 `result`）；④ `Room` 扩展 `node_visits/bkt_scores/updated_at`；⑤ `Template` 扩展 `knowledge_structure/progression_model`；⑥ 新增 `RoomSummary` 接口（`bkt_overview/progress_pct/current_node_name`） |
| 改 | `web/src/style.css` | 全局 design tokens（§2.2 CSS 变量）+ 基础排版，替换现有散落色值 |
| 改 | `web/src/App.vue` | 引入 AppHeader，56px 顶栏 |
| 改 | `web/src/pages/Home.vue` | 拆出 RoomCard/TemplateCard；新增状态概览条、空状态 |
| 改 | `web/src/pages/Learn.vue` | 三栏编排 + `framework` 状态合并（`GET /framework` 首载 + step 增量）；断点抽屉逻辑 |
| 新增 | `web/src/components/**`（§6.1 共 20 个） | — |
| 改 | `agora/steward.py` | `learn_step` 响应 framework 扩展（复用 `build_framework_context`）；新增 `/framework` 端点逻辑；`list_rooms` 附加字段（§5.3） |
| 改 | `agora/server.py` | 新增 `GET /api/rooms/{id}/framework` 路由 |

### 6.3 依赖决策：只引入图标库

- **引入 `lucide-vue-next`**（≈30KB gzip，tree-shakable，线性图标与 Linear 调性一致）。理由：当前全 emoji 图标在深色 SaaS 里廉价且各平台渲染不一致（Windows 上 emoji 风格差异尤其明显）；自维护 20 个内联 SVG 也可行但增加维护成本。
- **不引入 UI 框架**（保持无组件库现状，Vue 3 原生即可覆盖全部需求）；不引入状态管理库（页面级状态用 `ref/computed` + 可选的 `provide/inject`，单页面状态规模远未到 Pinia）。
- **M2 可选**：`codemirror`（代码编辑）—— 见 §7.2，需要时才装。

---

## 7. 分阶段实施计划

### 7.1 M1「框架感知 UI」—— 让现有后端能力全部可见（小步快跑，可落地上线）

**目标**：修复已知 bug + 把方法论框架、BKT、偏离、思考状态全部呈现，无新模态。

| # | 任务 | 产出 |
|---|---|---|
| M1.1 | 修 `tool_result` 徽章 Bug | 批改卡片雏形（读对字段） |
| M1.2 | 后端：`learn_step` framework 扩展 + `GET /framework` + `list_rooms` 附加字段（§4.5.4 / §5.3） | 3 处后端改动，均复用现有 `build_framework_context`/`bkt_scores`，零新逻辑 |
| M1.3 | Design tokens 全局化（§2.2） | style.css 变量 + 全局字体 |
| M1.4 | Learn 三栏重构：PanelFrame 折叠 + 断点抽屉 + 骨架屏/错误态 | Learn.vue 拆组件 |
| M1.5 | 左栏四区块（节点轨/节点卡/阶段轨/BKT 环+条+阈值线+遗忘风险） | NodeProgressRail/NodeInfoCard/StageStepper/BktPanel |
| M1.6 | 对话流升级：角色标识 + stage 徽章 + 批改卡片 + 偏离徽章 + ThinkingIndicator + reasoning 菜单 + 回合分组 | ChatStream 系列组件 |
| M1.7 | 右栏方法论控制台（协议/指南/偏离 feed/房间状态 + 视图切换） | MethodologyPanel 系列组件 |
| M1.8 | Home 重构：状态概览条 + 房间卡信息密度 + 模板卡领域差异徽章 + 空状态 | RoomCard/TemplateCard |
| M1.9 | interaction_mode 徽章 + node_visits 展示 | 贯穿 M1.5/M1.8 |

**M1 验收标准**：
- [ ] 工具徽章正确显示 `tool_result`（判分卡片含 correctness 结论）；原 Bug 归零
- [ ] 阶段协议（推荐动作/成功信号）、领域指南、学习者状态、偏离 feed 在右栏可见，数据来自新 API
- [ ] 用户 30 秒内能在页面上说出「当前学什么节点、掌握度约多少」
- [ ] BKT 环 + 0.85 阈值线 + 遗忘风险点正确渲染
- [ ] 三栏折叠/抽屉在 1024/768 断点行为正确；状态持久化
- [ ] `AGORA_LLM_PROVIDER=mock` 下全流程可用（不依赖 API key）
- [ ] 未引入 UI 框架；gzip 体积增量 < 100KB
- [ ] 键盘可达：输入框 Enter 发送、折叠按钮可 Tab 聚焦

### 7.2 M2「第一个真实交互模态」—— 选 Python 代码沙盒

**二选一决策：代码沙盒 > 物理白板**。理由：① Python 蓝图 4 个节点已全部声明 `interaction_mode: code_sandbox`，零蓝图改动即可落地；② 判定可自动化 —— 沙盒运行结果（stdout/断言）直接作为 `evaluate_answer` 的判分依据，与现有「判分 → BKT → 状态机」链路天然咬合；③ 代码 IDE 心智最贴「操作系统」定位；④ 白板（canvas + LaTeX + 手写/图形识别）工程量大、判定难以自动化，留作 M3。

**方向性设计**：

```
对话流内嵌（不新增页面）：
┌────────────────────────────────────────────────┐
│ [助教] 你做我评·拆解：用 if/else 实现……          │
│ 输入区切换为代码模式：                          │
│ ┌──────────────────────────────┬─────────────┐ │
│ │ 1  age = input("年龄?")      │  ▶ 运行      │ │
│ │ 2  if int(age) >= 18:        │  [切回对话]  │ │
│ │ 3      print("成年")         │             │ │
│ └──────────────────────────────┴─────────────┘ │
│ ╔═ 运行结果 ════════════════════╗              │
│ ║ 输入: 20 → 输出: 成年         ║  ✅ 通过 2/3 │
│ ║ 用例 3 失败: 输入 17 期望"未成年"║            │
│ ╚═══════════════════════════════╝              │
│ [发送给助教评估]                                │
└────────────────────────────────────────────────┘
```

| 项 | 设计 |
|---|---|
| 布局/组件 | 对话流内嵌 `CodeEditor.vue`（输入区 tab 切换「对话/代码」；轻量方案 = textarea + 行号 + 极简高亮，重方案 = codemirror 6）；`RunResultPanel.vue`（stdout/用例通过/错误高亮）；历史消息中的 `CodeBlock.vue`（只读展示） |
| 与后端/Agent 接口 | ① 新工具 `execute_code`（沙盒执行，安全：容器/受限进程 + 超时 5s + 资源限额）；② 蓝图 node 增可选字段 `sandbox: {language, initial_code, test_cases:[{input, expect}]}`；③ REST `POST /api/rooms/{id}/run {code}` → `{stdout, stderr, exit_code, test_results}`（走 Agent 工具链亦可，两者二选一，推荐独立 REST + 结果回填对话）；④ 判分升级：`evaluate_answer` 结合运行结果（通过用例数/断言） |
| 回合流 | 用户写码 → 运行（前端直接调 REST 看结果，不消耗 Agent 回合）→ 点击「发送给助教评估」→ 进入正常回合，助教基于运行结果判分 → BKT 更新 → 状态机推进 |
| 状态 | 代码模式下的草稿按房间暂存 localStorage，离开不丢失 |

**M2 验收标准**：
- [ ] 用户在对话中切换到代码模式、编写、运行、看到用例结果，全程 ≤3 次点击
- [ ] 运行结果回显后能一键「发送给助教评估」，判分进入 BKT
- [ ] 蓝图 `sandbox` 字段声明生效；mock 模式端到端可跑
- [ ] 沙盒安全：超时/资源限额/危险代码（`os.system` 等）被拦截并给出可读错误
- [ ] 移动端断点下代码模式可用（横向滚动，不破坏布局）

---

## 8. 设计成功标准（可衡量）

| 维度 | 指标 | 目标值 | 测量方式 |
|---|---|---|---|
| 上手速度 | 新用户从创建房间到发出第一条消息 | ≤ 5 分钟 | 埋点：`create → first step` 间隔 |
| 状态自明 | 用户能正确说出「当前学什么节点 / 掌握度约多少」 | 抽样 10 人 ≥ 8 人答对 | 可用性测试访谈 |
| 方法论可见 | 极客用户 3 步内找到偏离记录 feed | 100% 完成 | 任务测试 |
| 方法论价值感 | 查看过偏离/协议的极客用户对「AI 教学可解释性」评分 | ≥ 4/5 | 问卷 |
| 不打扰 | 方法论控制台折叠区块展开率 | ≥ 30%（说明被用而非噪音） | 埋点 |
| 粘性 | 单会话平均回合数 / 房间完成率 | ≥ 3 回合 / 较基线提升 | 埋点 |
| 性能 | learn_step 响应渲染耗时 / LCP | < 200ms / < 2.5s | Performance API |
| 技术债 | 工具徽章 Bug / 引入 UI 框架体积 | 0 / gzip 增量 < 100KB | 回归 + 构建产物 |

---

## 9. 方案总结（核心决策与理由）

本方案以「看得见的自学操作系统」为体验主张：对话是主界面，框架是仪表盘。视觉采用 Linear 式深色 SaaS 基座、保留蓝紫品牌双色并收敛为 token 体系，契合「内核/方法论」心智与长时间专注需求。Learn 页保留三栏骨架，重构为可折叠面板 + 断点抽屉；最大增量是把后端已存在但不可见的方法论框架（阶段协议/领域指南/学习者状态/偏离记录）通过新增 `GET /framework` API 完整呈现于右栏，使「OS 提供方法论」成为产品可感知的差异化资产。对话流升级聚焦三 Agent 角色区分、判分/偏离可见化（影响学习结果者展示，内部动作隐藏）、思考中指示与 reasoning 草稿的渐进披露。M1 让现有能力全部可见（小步快跑、mock 可测），M2 落地 Python 代码沙盒（判定可自动化、与判分链路天然咬合）。成功标准以「5 分钟首条消息、30 秒说出当前状态、偏离 feed 3 步可达」为核心度量。
