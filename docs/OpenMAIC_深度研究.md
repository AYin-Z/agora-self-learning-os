# OpenMAIC 深度研究报告

> 对象：THU-MAIC/OpenMAIC（Open Multi-Agent Interactive Classroom）｜30,178 stars / 5,044 forks｜MIT｜TypeScript/Next.js monorepo
> 方法：源码逐模块深挖（3 个研究通道并行：契约工程 / 课堂运行时 / 技能·存储·评测），全部引用真实文件路径与字段
> 日期：2026-09

## 0. 一句话总览

OpenMAIC 用**一份 Action 动词契约**统一了「模型决策 → 课堂 UI 操作」的全链路：内容层（@openmaic/dsl 契约工程）保证"存什么"可信，运行时层（ActionEngine）保证"模型怎么操作课堂"可控，技能/存储/评测层保证"教学法可扩展、状态可插拔、质量可衡量"。

---

## 1. 契约工程：stage DSL（内容即契约）

### 1.1 结构：Stage → Scene → Action

```
Stage（整门课）: id/name/style/whiteboard[]/videoManifest/agentIds/generatedAgentConfigs
  └─ Scene（场景）: 判别联合 type ↔ content.type 强绑定
       ├─ slide      → SlideContent{canvas: Slide(PPTist)}
       ├─ quiz       → QuizContent{questions: QuizQuestion[]}
       ├─ interactive→ InteractiveContent{widgetType, html|url, widgetConfig}
       └─ pbl        → PBLContent
  Scene 公共骨架 SceneCore: id/stageId/title/order/actions[]/whiteboards[]/multiAgent{agentIds,directorPrompt}
  └─ Action（AI 老师的操作原语，20 变体）
```

关键设计：`Scene` 用**分配式条件类型**在类型层强制 `type` 与 `content.type` 绑定（slide 场景不可能带 quiz 内容），配合 JSON Schema 的 `anyOf` 判别在跨语言侧镜像同一约束。`multiAgent` 是场景级的讨论配置（agentIds + directorPrompt）。

### 1.2 Action 动作族（AI 老师操作课堂的原语）

三类冻结清单按语义分区：`FIRE_AND_FORGET_ACTIONS=['spotlight','laser']`（视觉特效不阻塞，5s 自动清除）与 `SYNC_ACTIONS`（speech/wb_*/discussion/widget_*，必须等完成才执行下一条）。

- **特效**：`spotlight{elementId,dimOpacity}`、`laser{elementId,color}`
- **语音**：`speech{text,audioId?,voice?,speed}`
- **白板画图族 wb_\***：`wb_open` / `wb_draw_text{content,x,y,fontSize}` / `wb_draw_shape{rectangle|circle|triangle}` / `wb_draw_chart{bar|column|line|pie|...}` / `wb_draw_latex{latex,x,y}` / `wb_draw_table` / `wb_draw_line` / `wb_draw_code{language,code}` / `wb_edit_code{insert_after|delete_lines|...}` / `wb_clear` / `wb_delete{elementId}` / `wb_close`
- **互动 widget 族**：`widget_highlight{target}` / `widget_setState{state:Record<string,unknown>}`（直写仿真参数）/ `widget_annotation` / `widget_reveal`（target 为 iframe 内 CSS 选择器）

### 1.3 契约工程四支柱（全部零运行时依赖）

| 支柱 | 职责 | 关键语义 |
|---|---|---|
| **TS 单源 → JSON Schema** | `ts-json-schema-generator` 构建期生成 `dist/schema/*` 并发布 | `schema-roots.ts` 用具名非泛型根保住判别联合；`additionalProperties:false`（新增可选字段对 schema 消费者是破坏性变更，须同步升 artifact） |
| **validate（报告）** | `ValidationResult={valid}\|{valid:false, errors:{path(JSON-pointer),message}[]}` | 收集全部错误而非首错即停；`ACTION_REQUIRED_FIELDS` 表按变体列必填，与 schema 由测试锁步 |
| **normalize（修复）** | 填缺省（`ELEMENT_DEFAULTS` 单源）、派生几何、错误类型 fail loud | 幂等纯函数；`normalizeSlideWith({onInvalid:'drop'})` 给"模型/导入的野生输出"按元素降级而非整文档失败 |
| **version（迁移）** | `DSL_VERSION`（序列化格式版本，独立于 npm 版本）+ `DSL_MIGRATIONS` 有序阶梯 | `migrate()` 幂等、前向兼容（新文档不降级）、断档 fail loud；发布强制规则由 CI 卡住 |

**谁何时用**：生产者产出 → normalize（修复）→ validate（确认）；**持久化读取时 migrate**；跨语言消费者用 JSON Schema；模型输出走 `normalizeSlideWith({'drop'})`。

### 1.4 模型侧约束：不靠 tool-schema，靠"塑形+修复+兜底"

generation 侧无 function-call schema 注入，而是：
1. **提示词塑形**：prompt 注入真实元素/题目清单（模型才能引用真实 `elementId`）；指令标记隔离（`<<<INSTRUCTION …>>>`）
2. **分层 JSON 修复** `parseJsonResponse`：JSON.parse → **剥 `/think|thinking|reasoning/` 前缀（DeepSeek 思考标签！）** → 代码块提取 → 括号深度扫描 → 四级修复（重组属性片断、双重转义 LaTeX、补截断数组、jsonrepair）
3. **normalize 兜底** + **allowedActions 角色白名单**（学生 agent 不得模仿 spotlight/laser，非 slide 场景剥 SLIDE_ONLY_ACTIONS）
4. **指数退避重试**（5 次）+ **确定性默认回退**（`generateDefaultSlideActions` 等）——schema/parse 失败可重试，provider/HTTP 失败直接回退

---

## 2. 课堂运行时：从 LLM 决策到 UI 操作

### 2.1 两条生成路径，一个 Action 契约

- **无状态编排**（`lib/orchestration/director-graph.ts`，LangGraph）：`START → director → END | agent_generate → END`；director 单 Agent 纯代码、多 Agent LLM 决策（输出 nextAgentId / 'USER' / 'END'）；turn0 trigger 快路径
- **在线流式**（pi-Agent + 连通器）：工具白名单 beforeToolCall + 配额 afterToolCall + 超时

**模型输出格式**：结构化 JSON 数组 `[{"type":"text","content":"..."},{"type":"action","name":"wb_draw_text","params":{...}}]`——文本=自然语音，action=静默工具调用。两条路径产出**相同 `{actionName, params}`**，经 SSE emit `{type:'action', actionId, actionName, params, agentId}`，派发前按 `getEffectiveActions(allowedActions, sceneType)` 二次过滤。

### 2.2 ActionEngine：唯一执行入口

`lib/action/engine.ts` 的 `ActionEngine.execute(action)`：spotlight/laser fire-and-forget 立即返回；speech/wb_*/widget_* 同步阻塞到完成。落点：
- 白板：params → PPTElement → `stageAPI.whiteboard.addElement()`
- widget：`sendWidgetMessage` → iframe postMessage（`HIGHLIGHT_ELEMENT/SET_WIDGET_STATE/ANNOTATE_ELEMENT/REVEAL_ELEMENT`，等 300ms）

### 2.3 白板：追加式操作日志而非全量快照

`lib/whiteboard/runtime/`：操作日志（`element_added/deleted/cleared/code_lines_edited`，operationId + payloadVersion + **sha256 去重** + seq），**折叠（fold）**成 Whiteboard 状态（elements/background/animations），经 RuntimeStore 持久化 + browser-projection 投影到前端 store。LLM 只发增量，按 seq 应用——天然支持重放、多人守恒、断线恢复。

### 2.4 Quiz 判分：双通道

选择题/多选：**本地精确匹配**（排序后 arraysEqual，顺序无关）；简答题：`correct=null` 路由给 AI 评分器（`commentPrompt` 引导 rubric）。

---

## 3. 技能 / 存储 / 评测

### 3.1 技能系统：SKILL.md = 方法论指令

23 个教学技能目录（curriculum-planner、deep-research、deep-interactive、**feynman-learning**、lecture/workshop/vocational style、spiral-curriculum、understanding-by-design、slide-craft、stage-design、pptx-import…）。格式：

```markdown
---
name: feynman-learning
title: 费曼学习法
description: Use when…/Do not use when…（触发条件）
---
# 正文：教学法 + 页面 brief（映射 slide/quiz/interactive 场景类型）
#      + roster（老师/小白代理/错念代理）+ 逐页验收清单 + 能力边界
# 技能间互引句柄：/stage-design、/learning-to-learn
```

技能是**纯方法论指令**，由 Agent Runtime 的工具执行（`create_stage→set_roster→generate_scene→list_scenes→read_stage→generate_actions→generate_tts`）。用户技能 `my-` 前缀、上限 50、正文 ≤64KiB、set/str_replace 补丁编辑。

### 3.2 存储：DSL 决定"存什么"，storage 决定"存哪"

原语：KVStore（device/account 作用域）、AssetStore（分配式 `ast_`+128bit id → registry{contentHash,mime} → 内容寻址，**content-hash 不出包**）、DocumentStore（读时 dslVersion 迁移、写时 DSL 校验）、RuntimeStore（append-only + 单会话单调 seq，**绝不靠时间戳**）。**每个原语一份实现无关契约套件**（`*-contract.ts`），browser/HTTP/PG 三后端跑同一套，杜绝静默分叉。

### 3.3 评测：确定性 + LLM-as-judge 双轨

- **确定性**：END-rate 回归（机械解析 director 决策防"导演提前结束"，pre/post-fix delta 阈值）
- **LLM-as-judge**：rubric 系统提示 + JSON 输出 + temperature 0 + `asStrictBool`；判"先漂移后回答"（`leads_with_answer/answered_anywhere/reason`）等语义病理
- **场景**：真实课堂转写（`case_id/description/agents/messages/agentResponses/turnCount`），复现真实 issue（#511）

---

## 4. 对 Agora 的落地路线图（三通道综合）

### 4.1 契约层：Blueprint 静态 YAML → 可校验的文档契约（借鉴 DSL 四支柱）

1. **Pydantic 单源 + JSON Schema 镜像**：`Blueprint` 模型 `model_json_schema()`；`pedagogy_flow` 项做**判别联合**（stage 判别绑定内容字段，模仿 `Scene.type↔content.type`），`interaction_mode`/`knowledge_type` 升入 schema 枚举
2. **validate/normalize/migrate 三层放 L1**（零 LLM 纯代码）：`validate_blueprint`（路径化错误）、`normalize_blueprint`（填缺省、幂等）、`migrate_blueprint`（`blueprint_version` + 迁移阶梯，读蓝图时先 migrate→normalize→validate）
3. **模型经契约工具操作蓝图**：`blueprint_read/blueprint_search/blueprint_patch` 工具（对标 stage DSL 工具），被 normalize+validate 包裹；模型产 JSON 前先做 **DeepSeek 思考标签剥离**（/think、reasoning_content——我们的 llm.py 已能拿到，注意别把 thinking 文本喂进 JSON 解析）
4. **角色白名单**：Architect/Coach/Companion 各自可改字段集（主教=流程结构、助教=知识点与批改、学伴=情绪字段），防越权与模仿

### 4.2 运行时层：给三 Agent 加"教师可操作 UI"能力（借鉴 Action 契约）

1. **统一 Action 动词契约**（平台无关 JSON：`{actionName, params}` 判别联合 + 校验），与 @openmaic/dsl 的 action.ts 同构但按 Agora 裁剪：`wb_*`（白板画图）+ `widget_setState`（仿真参数）+ `speak`（语音）起步
2. **MessageBus 承载动作事件**：Action 加 `{actionId, actionName, params, agentId}`；按 fire-and-forget（不阻塞）/ synchronous（阻塞到白板完成）分区——**我们的白板正好从"学生自玩+文本快照"升级为"助教回合可发 wb_ 动作"**
3. **白板改追加式操作日志**（operationId + seq + 折叠成状态）：现在 WhiteboardEditor 是纯本地 Canvas 状态，升级为操作日志后模型动作可重放、可审计
4. **allowedActions 角色门控在总线派发处过滤**（teacher=全部，coach=白板，companion=无）——安全边界

### 4.3 生态层：SKILL.md 式蓝图市场 + 语义判分

1. **蓝图 = 方法论技能**：Agora blueprint.yaml 升级为 SKILL.md 式单元（frontmatter name/title/description 触发条件 + 教学法正文 + 领域异质性声明 + 验收清单），互引句柄（`/stage-design`）——这是蓝图市场（EduHub 类比）的文件格式基础
2. **LLM-as-judge 替换关键词 stub**：mastery_assess 升级为 rubric + JSON + strict bool（OpenMAIC 的 `asStrictBool` 拒绝非布尔）；判分要能抓语义病理（"先漂移后回答"在 Agora 对应"学生话多但没答到点"）
3. **Harness 场景库**：真实教学转写（case_id/agents/messages 结构）引入，补合成场景之不足

---

## 5. 结论

OpenMAIC 给 Agora 的最大资产不是功能（不追），而是**三个工程范式**：
1. **内容契约工程**（validate/normalize/migrate 分层 + 模型侧修复优先于让模型懂 schema）——Agora 蓝图协议的下一个形态
2. **Action 动词契约 + 追加式操作日志**——"模型操作课堂 UI"的最小可信架构（teacher-action 路线图）
3. **方法论指令文件（SKILL.md）+ 单原语契约套件 + 双轨评测**——蓝图市场、存储演进、Harness 升级三件事的文件级答案

**Agora 差异化依然成立**：OpenMAIC 没有掌握度模型/间隔复习/三层记忆/教学法 Harness——它做"好内容 + 好表演"，Agora 做"好方法 + 好测量"。用 OpenMAIC 的契约工程把 Agora 的蓝图变成"模型可安全操作的教学法文档"，Agora 就从"静态蓝图平台"进化为"模型与 OS 共同生长的教学法操作系统"。
