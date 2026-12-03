# OpenMAIC 竞品研判

> 分析对象：THU-MAIC/OpenMAIC（Open Multi-Agent Interactive Classroom）
> 热度：30,178 stars / 5,044 forks（2026-09 数据，创建于 2026-03-11）
> 许可证：**MIT**（v0.3.0 起由 AGPL-3.0 改为 MIT）｜论文：JCST'26（DOI 10.1007/s11390-025-6000-0）
> 技术栈：Next.js 16 / React 19 / TypeScript / LangGraph / Tailwind，pnpm monorepo，PostgreSQL 可插拔
> 分析日期：2026-09-02

## 一、它是什么

**OpenMAIC = 开放多智能体交互课堂**：一句话或一份资料 → 一键生成一整门沉浸式课程（Slides / Quiz / 互动仿真 / PBL / 思维导图等场景），然后由「会说话、会画白板、会点名讨论」的 AI 老师 + AI 同学实时授课。v1.0.0（2026-08-27）新增 **Agent workbench**：聊天式规划课程、逐步构建/修订每个页面、会话可持续/取消/续跑。

核心能力：
- **两段式生成管线**：大纲（Outline）→ 场景（Scenes，每个大纲项变成丰富场景）
- **stage DSL**：课程用结构化 DSL 描述，agent 通过**显式工具**读/搜/原子化 patch 场景（不编辑不透明 blob）
- **五类互动 UI**：3D 可视化 / 仿真实验 / 知识游戏 / 思维导图 / 在线编程
- **AI Teacher Guidance**：AI 老师**主动操作 UI** 引导学生（高亮关键区、设置条件、给提示）
- **课堂组件**：Slides（语音旁白+激光笔）、Quiz（实时 AI 判分）、交互仿真（物理模拟器）、PBL（与 AI 协作做项目，有里程碑与交付物）
- **多 Agent 交互**：课堂讨论（点名）、圆桌辩论（不同人格 + 白板插画）、Q&A 模式
- **多模态**：TTS（VoxCPM2 语音克隆）、ASR（FunASR 本地）、图像/视频生成、Web 搜索
- **导出**：可编辑 .pptx / 离线可用的交互 .html（内联资源，气隙网可用）/ .maic.zip
- **OpenClaw 集成**：飞书/Slack/Telegram 等 20+ IM 里直接生成课堂
- 20 个内置 skills + 用户自写 skills；12 语言；15+ 模型提供商（全 provider-neutral）
- `@openmaic/*` SDK（DSL/renderer/importer）发到 npm

## 二、与 Agora 愿景的关系：它实现了 PRD 里的"画面"，没实现"内核"

OpenMAIC 用 30k stars 证明了一件事：**Agora PRD 里"推门而入的沉浸教室"（AI 老师画白板、调仿真、点名学生、实时判分）是市场极度渴求的形态**。对照 Agora 蓝图：

| Agora 愿景层 | OpenMAIC 状态 |
|---|---|
| L4 渲染：沉浸教室画面（白板/仿真/语音/点名讨论） | ✅ **完成体**——五类互动 UI + AI teacher action + 语音，几乎就是 PRD 描述逐条实现 |
| 蓝图协议（结构化声明教学内容） | ✅ **同源思想的高级版**——stage DSL + agent 显式工具（read/search/patch），模型可规划/生成/修订整门课 |
| interaction_mode 多模态 | ✅ 全部落地且更多（3D/游戏/思维导图） |
| 教学法内核（状态机/BKT/框架服务） | ❌ **完全没有**——无掌握度模型、无教学法调度、无学习方法论 |
| 个性化/终身记忆 | ⚠️ 只有浅层 learner runtime 记录，无 DeepTutor 式三层记忆 |
| 方法论可解释/评测 | ❌ 无（eval/ 目录是其生成质量的评测，非教学法评测） |

**结论：OpenMAIC 是"内容生产 + 课堂表演"之王；DeepTutor 是"对话辅导 + 记忆"之王；两者都没有"教学法"——Agora 的差异化（方法论框架、掌握度门控、间隔复习、三层记忆、教学法 Harness）在三大项目中依然独占。**

## 三、三方格局（Agora 的坐标）

| | DeepTutor (HKUDS) | OpenMAIC (THU-MAIC) | Agora |
|---|---|---|---|
| 核心 | 终身个性化辅导 | 交互课堂生成 | 自学方法论操作系统 |
| 中心资产 | 三层记忆 | 内容 DSL + 课堂场景 | 教学法内核 + 框架服务 |
| stars | ~26k | ~30k | — |
| 协议 | Apache-2.0 | MIT | MIT/Apache-2.0 |
| 教学法 | 浅（mastery gate） | 无 | **深（可证伪）** |
| 沉浸模态 | 少 | **全（业界最全）** | 起步（白板 MVP） |
| 对 Agora | 可吸纳（已完成） | 可参考 UI/DSL/语音 | — |

## 四、值得 Agora 借鉴的点（MIT，可直接参考代码）

1. **stage DSL + 显式工具操作**（最高价值）：Agora 的 blueprint.yaml 是静态的，模型只能读不能改。OpenMAIC 验证了「内容 = 模型可用工具操作的结构化文档」模式（read/search/patch/生成/插入/重排页面）。这正是 Agora PRD 黄金时代"管家自主编写蓝图"的工程形态——下一步可给 Agora 加 `blueprint 工具集`（读/搜索/改节点），让模型能修订房间蓝图。
2. **五类互动 UI 的组件形态**：Agora M2 白板只有抛体运动；OpenMAIC 的仿真/3D/思维导图/在线编程 + **AI 老师主动操作 UI**（高亮/设参/提示）是模态演进的路线图参考。`teacher action` 模式可先移植到 Agora 白板：助教回合里模型调用"设置 v0=30、播放"工具，学生看得到老师在操作。
3. **本地语音栈**：FunASR（ASR）+ VoxCPM2（TTS 克隆）+ Lemonade 的 provider 抽象——Agora 英语口语房间（voice 模态）直接套用其 provider-neutral 设计。
4. **PBL 场景**：项目式学习是 Agora 5 蓝图之外的天然新领域，其"角色 + 里程碑 + 交付物"结构可直接进蓝图协议。
5. **授权变化信号**：AGPL→MIT 的商业化友好转向 + 30k stars，说明 AI 教育开源项目的主流变现路径是「开源核心 + 托管服务」（open.maic.chat 提供 hosted demo）。

## 五、不借鉴清单

- LangGraph/Next.js/Postgres monorepo 全家桶（技术栈鸿沟，Agora 保持 Python+Vue 轻量）
- 课程生成/PPT/视频导出管线（内容生产不是 Agora 核心）
- 角色表演式多 Agent（Agora 三 Agent 是教学分工，不是表演团）

## 六、对 Agora 的下一步启示（按优先级）

1. **P1：蓝图工具集**——给 agent 加 read_blueprint / patch_blueprint 工具（对标 stage DSL 工具），让模型能按学习者表现修订房间蓝图（v1 限定在偏离协议框架内：修订需报告理由）——这是"OS 提供框架、模型自主"愿景的关键一跃。
2. **P1：白板升级 teacher-action**——模型回合内能操控仿真参数并广播给学生（先在本机白板实现）。
3. **P2：语音模态调研**——英语房间接 FunASR/VoxCPM2 本地栈的可行性。
4. **持续差异化**：不追内容生成广度，把"教学法可解释 + 记忆可审计 + 掌握可证伪"做成三大项目中唯一的论文级资产。

## 七、一句话结论

OpenMAIC 抢走了"沉浸课堂"的心智并证明了市场，DeepTutor 抢走了"个性化记忆"的心智并证明了刚需——两家都没碰"教得科不科学"。Agora 的窗口：**用 OpenMAIC 的画面（模态路线图）+ DeepTutor 的记忆（已吸收）+ 独占的教学法内核，走出"通用 AI 课堂 → 自适应学习操作系统"的品类差。**
