# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目定位

Agora · 自学操作系统 — 一个「自学元操作系统」容器，不教具体课程，而是让「学会任何东西」这件事可行。当前处于 **Phase 1（琥珀时代）**：教学内核成形，官方手写 5 个领域蓝图，AI 只做填充与微调。详细愿景与工程铁律见 `PRD_V2.0.md`。

## 常用命令

```bash
# 安装（可编辑模式 + 开发依赖）
pip install -e ".[dev]"

# 启动 API 服务（默认 :8000，带 reload）
agora serve                      # 等价于 uvicorn agora.server:app
agora init                       # 初始化 ~/.agora/
agora rooms                      # 列出已有房间
agora create calculus            # 从 blueprints/calculus.yaml 创建房间

# 前端（Vite dev server，代理 /api 与 /ws 到 :8000）
cd web && npm install && npm run dev
cd web && npm run build          # vue-tsc --noEmit + vite build → web/dist/
                                 # server.py 检测到 web/dist/ 后会挂载为静态站点

# 测试（当前是可执行脚本形式，非 pytest 收集）
PYTHONPATH=. python tests/test_core.py        # 蓝图解析 + 状态机 + 端到端链路
PYTHONPATH=. python tests/exp_progression.py # 领域异质性证伪实验（linear vs interleaved）
```

**`PYTHONPATH=.` 是必需的**：仓库同时有一份 `agora` 装进了 site-packages，直接 `python tests/xxx.py` 时 `sys.path[0]` 是 `tests/`，会解析到那份过期副本并报 ImportError。用 `pip install -e` 重装或始终带 `PYTHONPATH=.`。

`pyproject.toml` 声明了 pytest 但环境里未必装；`tests/test_core.py` 里 `BLUEPRINTS_DIR` 是硬编码绝对路径（改动测试时注意）。跑 Test Harness 没有 CLI 入口，需要手写脚本：

```python
from pathlib import Path
from agora.steward import Steward
from agora.testing.runner import ScenarioRunner, BUILTIN_SCENARIOS
r = ScenarioRunner(Steward(blueprints_dir=Path("blueprints")), verbose=True)
print(r.run_all().to_markdown())        # 或 r.run_scenario(BUILTIN_SCENARIOS[0])
```

## 架构：四层，模型依赖自下而上递增

```
L4 渲染层    web/ (Vue 3 + Vite)                     — 零模型依赖
L3 教学执行  agora/agents/ (三 Agent + MessageBus)   — 中依赖（强约束 + 状态机兜底）
L2 管家      agora/steward.py                        — 弱依赖
L1 内核      agora/kernel/ (状态机 / BKT / FS / 蓝图) — 零依赖，纯代码逻辑
```

这个分层是设计铁律：**教学流程的推进决策必须留在 L1 的纯代码里，不交给 LLM**。Agent 只负责「在给定阶段说什么」，「下一步是哪个阶段」由状态机决定。

### 两级状态，别混淆

一个房间同时有两个进度指针（`agora/models/__init__.py` 的 `Room`）：

- `current_stage: int` — 走到 `blueprint.pedagogy_flow` 的第几个**节点**（如「导数入门」）
- `current_learning_stage: LearningStage` — 在该节点内部走到教学法的第几个**阶段**

节点内阶段由 `StateMachine` 推进：`CONCEPT → EXAMPLE → GUIDED_HINT → GUIDED_DECOMPOSE → GUIDED_PATH → SUMMARY`。引导阶段连续失败 `max_retries` 次（蓝图 `guardrails.max_retries`）会回退到 `EXAMPLE` 复习。

跨节点跳转由 `next_node_index()` 决定，只在内部状态机走到 `SUMMARY` 时触发。

### 领域异质性：蓝图声明字段驱动，不靠 LLM 即兴

同一套状态机读不同蓝图 → 走出不同学习节奏。蓝图两个可选字段承担全部差异：

| 字段 | 取值 | 落点 |
|------|------|------|
| `knowledge_structure` | `layered` / `narrative` / `spiral` / `immersion` | 声明性，供提示词与未来策略使用 |
| `progression_model` | `linear` / `interleaved` / `iterative` / `networked` | `next_node_index()` 的分支依据 |

已实现分支：`linear`（走完即结课，微积分）、`interleaved`（按 BKT 掌握度选最弱节点轮转复现，全部达 0.85 且访问 ≥2 次才结课，英语口语）。`iterative` / `networked` 目前按 linear 兜底。默认 `layered/linear` 保证旧蓝图零改动兼容。

**新增领域行为时优先加 `progression_model` 分支，而不是给 Agent 加提示词。** 理由：LLM 可靠地做「领域→结构类型」分类，不可靠地「从零发明教学法」。`tests/exp_progression.py` 是这个抽象是否生效的证伪实验，改动 `next_node_index()` 后跑它。

### Agent 系统：事件驱动，不是顺序调用

`agora/agents/` 是当前实现（`agora/roles/` 是被它取代的旧版顺序实现，**已无引用，属死代码，勿在其上开发**）。

三个 Agent 各是一个状态机 `IDLE → OBSERVING → THINKING → ACTING/WAITING → DONE`，通过 `MessageBus` 上的 `Event` 通信，靠 `TurnToken` 保证同一时刻只有一个发言。`bus.run_turn()` 循环调 `agent.step()` 直到所有 Agent `DONE` 或超时（30s / 30 次迭代上限）。

- **ArchitectAgent（主教）** 优先级 1 — 只在 `concept` / `example` / `summary` 发言，引导阶段 `_exit_condition` 立即返回 True 保持沉默
- **CoachAgent（助教）** 优先级 2 — 只在 `guided_*` 活跃，按级别递增干预强度，通过 `evaluate_answer` 工具判分
- **CompanionAgent（学伴）** 优先级 3 — 仅在 `retry_count >= 2` 或 `summary` 时介入情绪支持

扩展 Agent 时要覆盖的钩子（`agora/agents/base.py`）：`_filter_relevant`（哪些事件与我相关）、`_exit_condition`（本轮何时闭嘴）、`_fallback_think`（无 LLM 时的确定性行为）、`_build_system_prompt`。

**`_fallback_think` 不是可选的。** `AGORA_LLM_PROVIDER=mock`（默认）时整个系统靠 fallback 跑通，测试与 Test Harness 全部依赖它，不能有 API key 才能工作的路径。

`Action.role` 由 Bus 在派发时填入（`bus.py` 中 `action.role = agent.role.value`），前端靠它区分说话人 — 新增 Action 产出路径时别丢这个字段。

### 一步交互的完整链路

`Steward.learn_step()`（`agora/steward.py`）是理解系统的入口，顺序为：
载入 Room + Blueprint → 恢复 StateMachine → 组装 context → `bus.run_turn()` → 从 `evaluate_answer` 工具结果取 `correctness`（≥0.6 为 success）→ 引导阶段则用节点 keywords 更新 BKT → `sm.advance(success)` → 若到 `SUMMARY` 则 `next_node_index()` 选下一节点 → 写回 `room.json` + `history/`。

### 方法论框架服务（Framework Service）

`agora/kernel/framework.py` 是 OS 提供给模型的方法论片段（纯代码，零 LLM 依赖）。与旧状态机护栏的区别：状态机是「限制」（模型不能越界），框架是「赋能」（模型自由执行，偏离需报告原因）。

每回合 `Steward.learn_step()` 组装 `FrameworkContext`（阶段协议 + 领域指南 + 学习者状态 + 偏离历史），渲染为文本注入三个 Agent 的 system prompt——模型每回合从 OS 拉取方法论片段。

- **STAGE_PROTOCOLS**：6 个教学阶段的推荐动作 / 成功信号 / 允许偏离情形（方法论手册）
- **DOMAIN_GUIDES / PROGRESSION_GUIDES**：蓝图声明字段（knowledge_structure / progression_model）→ 教学策略
- **偏离协议**：模型判断需要偏离默认流程时，必须先调用 `report_deviation(reason, target)` 工具说明原因；`apply_deviation()` 解析 target（`reteach_concept` / `reteach_example` / `advance` / `stay`）决定是否调整状态机。偏离记录写入 history 的 `framework` 字段，Harness 统计 `deviation_count` / `adherence_rate` / 偏离原因
- 新增阶段或领域行为时，扩展 `STAGE_PROTOCOLS` / `DOMAIN_GUIDES`，**不要**给 Agent 加提示词

验证：`PYTHONPATH=. python tests/test_framework.py`（阶段协议完备性 + 领域指南覆盖 + 偏离解析/应用 + 端到端）。

### 知识类型门控 + 间隔复习（DeepTutor 双设计吸收）

- **knowledge_type**（`KnowledgeType`：memory/procedure/concept/design）：蓝图节点可选字段，默认 concept 兼容旧蓝图。判定双通道：CONCEPT/DESIGN 节点助教调 `mastery_assess`（定性门控，Feynman 式解释判分，当前为关键词 stub，Phase 2 换 LLM-as-judge）；MEMORY/PROCEDURE 调 `evaluate_answer`（定量）。`Steward.learn_step` 的成败判定同时认两个工具。
- **间隔复习**（`agora/kernel/scheduler.py`）：知识类型 → 间隔序列（MEMORY [0,1,3,7,14,30,60] 等），`next_node_index` INTERLEAVED 分支按「到期优先（is_due）→ 最接近到期兜底」调度；`Room.last_reviewed_days` 每回合推进（访问节点归 0，其余 +1）；`framework.learner.next_review` 提供各节点距下次复习天数。linear 房间不受影响（参数缺省 None 退回旧逻辑）。
- **mastery 策略 B**（`agora/kernel/mastery.py`）：近因加权正确率 + 置信上限（1 次封顶 0.5），与 BKT 并列。Harness 每场景并行维护两个 tracker，输出 `bkt_prediction_accuracy` / `recency_prediction_accuracy` / `better_strategy`（样本 ≥5 才裁决）——教学法数学可替换、可证伪。

### 三层记忆（MemoryStore）

`agora/kernel/memory.py`（借鉴 DeepTutor，Apache-2.0）：`~/.agora/rooms/{id}/memory/{L1,L2,L3}/`，文件式可审计。

- L1 = 现有 `history/` 事件流（零复制）；L2 = 按节点摘要 `L2/node_{节点}.md`（事实条目引用 L1 文件名，含判分/情绪/偏离统计）；L3 = `L3/profile.md`（偏好/薄弱/节奏/高光，附 L2 溯源）
- 触发：`create_room` 建布局；节点到 SUMMARY 完成时 `consolidate_node(节点)` + `synthesize_profile()`（失败不影响教学主流程）
- 接口：`MemoryStore(fs, room_id)` → `ensure_layout/read_l1/consolidate_node/synthesize_profile/read_l2/read_profile`（LLM 版为预留骨架）
- API：`GET /api/rooms/{id}/memory` → `{l2, profile}`
- 测试：`PYTHONPATH=. python tests/test_memory.py`（38 项断言）

### BKT

`agora/kernel/bkt.py`，标准四参数贝叶斯知识追踪（`p_learn` 0.3 / `p_slip` 0.1 / `p_guess` 0.2 / 初始 0.3），掌握阈值 0.85。追踪粒度是蓝图节点的 `keywords`。注意 `Steward.bkt_trackers` 是**进程内内存**，只把结果快照写入 `room.bkt_scores`，重启后 `history` 不重放 — 长期持久化尚未实现。

## 状态持久化

全部状态在 `~/.agora/`（**不在仓库内**，已 gitignore），结构见 `agora/kernel/fs.py` 头部注释。每个房间是 `rooms/{room_id}/` 下的 `room.json` + `blueprint.yaml` + `history/{timestamp}.json`。

创建房间会把蓝图**拷贝**进房间目录，所以改 `blueprints/*.yaml` 不影响已有房间。跑测试/Harness 会真的在 `~/.agora/rooms/` 里堆房间，没有清理逻辑。

## 前端（Web UI）

Vue 3 + Vite + vue-router + 原生 scoped CSS（dark-saas tokens 在 `style.css`），无 UI 框架、仅 lucide 类轻依赖（当前连图标库都未引入，用 emoji/字符）。

- `web/src/pages/Home.vue` — 房间走廊：模板卡（领域差异徽章：interaction_mode / knowledge_structure / progression_model）+ 房间卡（进度/_meta 信息）
- `web/src/pages/Learn.vue` — 三栏：左「知识框架 + 学习者状态」（节点轨/节点卡/阶段轨/BKT 面板）、中「对话流」（回合分组 + 批改卡片 + 偏离徽章 + 思考中指示）、右「方法论控制台」（阶段协议/领域指南/偏离 feed/房间状态，可切换简洁视图）
- `web/src/components/` — chat/ learn/ whiteboard/ 三个子目录
- **M2 物理白板**：`whiteboard/WhiteboardEditor.vue`（Canvas 抛体运动仿真：参数滑杆 + 播放 + 轨迹 + 快照发消息）；`blueprints/physics.yaml` 节点声明 `interaction_mode: whiteboard`（可选 `whiteboard: {scene, params}` 字段），前端据此在输入区显示「对话/仿真白板」切换
- 后端 API：`GET /api/rooms/{id}/framework` 返回框架全量（阶段协议/领域指南/学习者/偏离历史）；`learn_step` / `start_learning` 的 `framework` 字段含全量信息；`list_rooms` 每房间带 `_meta`（current_node_name/progress_pct/bkt_overview）
- 构建：`cd web && npm run build`（vue-tsc 严格检查 + vite → web/dist/，server.py 自动挂载）

## LLM 配置

`AGORA_LLM_PROVIDER` = `mock`（默认）/ `openai` / `deepseek` / `ollama`，`AGORA_LLM_MODEL` 指定模型；见 `.env.example`。`agora/agents/llm.py` 统一成 OpenAI 兼容的 `.chat(messages, tools, temperature)` 接口，`openai` 包是按需 import 的可选依赖。`server.py` 在模块加载时从环境变量读一次，改配置需重启。

**`.env` 自动加载**：`llm.py` 模块导入时会读取项目根目录 `.env`（极简解析器，无 python-dotenv 依赖；已存在的环境变量优先）。配置项：

- `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` — API Key
- `AGORA_LLM_THINKING=enabled|disabled` — DeepSeek 思考模式开关（默认 enabled）
- `AGORA_LLM_REASONING_EFFORT=low|medium|high|xhigh|max` — 思考强度（默认 high，开满用 max）

**思考模式 + 工具调用的契约**（DeepSeek 官方要求，`agora/agents/base.py` 已处理）：同一回合内后续请求必须完整回传 `reasoning_content` 与 tool 消息，否则 API 400。实现为 `Agent._api_transcript`：回合内真实 API 往返消息原样保留，`reset_for_turn()` 时清空。真实 LLM 下 `Steward` 会把 `bus.turn_timeout` 放宽到 120s（思考模式单轮可能远超 30s）。

## 其他

`build/` 是过期的构建产物副本，不要在里面改代码。`generate_doc.py` 与 `Agora_项目书_V2.html` / `.docx` 是项目书生成物，与运行时无关。代码注释和文档一律中文。
