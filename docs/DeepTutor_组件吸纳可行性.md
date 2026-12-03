# DeepTutor 组件吸纳可行性分析

> 分析对象：HKUDS/DeepTutor（main 分支，v1.5.13 时代源码，2026-08-17）
> 许可证：**Apache License 2.0**（已实证 LICENSE 文件，202 行标准文本）
> 分析日期：2026-08-19

## 0. 许可证结论（先讲合规）

**Apache 2.0 允许：** 复制、修改、再分发、商用、闭源使用，条件：

1. 保留原版权声明（NOTICE 或文件头注明来源）
2. 附带 LICENSE 副本（修改后再分发时）
3. 修改的文件需显著声明改动
4. 不得使用原项目名称/logo 暗示背书

**对 Agora 的含义**：MIT/Apache 双协议的 Agora 与 Apache 2.0 完全兼容（MIT 兼容 Apache 2.0）。吸纳组件后应在 `docs/NOTICE.md` 登记来源（他们自己的 `THIRD_PARTY_NOTICES.md` 就是这么做的，说明这是成熟实践）。**没有传染性义务**——不必把 Agora 改成 Apache 2.0。

---

## 1. 关键前提：Agora 与 DeepTutor 的工程形态差异

| | Agora | DeepTutor |
|---|---|---|
| 规模 | ~3k 行 Python，单体 | 25 万行 Python + Next.js |
| 异步模型 | 同步（fastapi 同步路由 + 同步 bus） | asyncio 优先 |
| 依赖哲学 | 零依赖内核（L1）+ 按需可选 | 全家桶（LlamaIndex/RAG/MCP/Manim…） |
| 架构 | 四层（内核/管家/Agent/渲染） | 单 agent loop + 插件 |

**直接拷贝代码会引入 asyncio 撕裂和依赖爆炸**——所以吸纳策略是：**抄纯逻辑与数据格式，不抄框架代码**。按此原则分三类。

---

## 2. A 类：纯逻辑可直接移植（高价值，推荐立即做）

### 2.1 `learning/mastery.py`（~80 行核心）—— 升级 Agora 的 BKT

**它是什么**：`compute_mastery(correctness: list[bool]) -> float`，近因加权正确率：

```python
_RECENCY_WEIGHTS = (0.5, 0.7, 0.85, 0.95, 1.0)   # 越近越重
_CONFIDENCE_CAP = {1: 0.5, 2: 0.8}               # 证据不足封顶

score = 加权正确率，且 min(score, cap[len(recent)])
```

即：一次答对最多 0.5 分，两次最多 0.8 分——**"运气不能掌握知识点"**。文件注释明确说："这是教学法数学唯一驻留点，要换 IRT/BKT 只改这一个函数"——**与 Agora 的 BKT 定位完全同构，Agora 可以直接照此模式把 `bkt.py` 做成可替换策略**。

**对 Agora 的用法**：
- 短期：在 `agora/kernel/` 加 `mastery.py`（近因加权 + 置信上限），与 BKT 并行计算，Harness 对比两者谁更能预测模拟学生的真实对错（`student.last_was_correct` 已有）
- 中期：`evaluate_answer` 的 correctness 连续值直接进近因加权（现在是布尔对错），更平滑

### 2.2 `learning/policy.py`（364 行纯决策）—— 知识类型感知门控

**它是什么**（文件头注释就是设计文档）：
- **知识类型**：MEMORY / PROCEDURE / CONCEPT / DESIGN 四类
- **门控**：MEMORY/PROCEDURE 定量（recency-weighted accuracy ≥ 0.9，注释点名 Alpha School 的"90% 才前进"）；CONCEPT/DESIGN 定性（Feynman 式解释，由 tutor 的 `mastery_assess` 判）
- **推进原则**："advancement is computed from what is mastered, never tracked by a stage counter"——学过的知识点可 test-out 跳过

**对 Agora 的用法**：Agora 蓝图节点加可选字段 `knowledge_type: memory|procedure|concept|design`（默认 concept）。状态机据此：
- `concept/design` 节点 → 掌握判定交给 LLM-as-judge（Feynman 解释自评）而非 keyword 匹配 —— **这直接缓解 Agora 最大的 stub（keyword 判分）**
- `memory/procedure` 节点 → 继续定量门控（BKT 或新 mastery）
- interleaved 推进的"掌握阈值 0.85"升级为"按类型阈值"（0.9 定量 / 定性布尔）

### 2.3 `learning/scheduler.py`（间隔复习表）—— 升级 interleaved 推进

**它是什么**：知识类型 → 间隔序列，`SpacedRepetitionScheduler` 纯逻辑：

```
MEMORY:    [0, 1, 3, 7, 14, 30, 60] 天
CONCEPT:   [3, 7, 14, 30]
PROCEDURE: [3, 7, 14]
DESIGN:    [14, 28]
```

**对 Agora 的用法**：Agora 的 `next_node_index()` interleaved 分支现在只看"掌握度最低 + 访问次数最少"——升级为真正的间隔复习：节点加 `last_reviewed_at`，到期才轮转，掌握度高的节点间隔拉长。英语口语房间立刻受益（这就是"遗忘曲线插空"的正规实现）。

### 2.4 `services/sandbox/spec.py`（~100 行，依赖-free 值类型）—— M2 代码沙盒的规格

**它是什么**：`IsolationLevel`（system=容器/bubblewrap / application=进程内路径检查 / off）+ `ResourceLimits`（timeout_s=30, memory_mb=512, max_output_chars=10000, cpu_seconds）+ `Mount`。文件头写明"保持无依赖，backend 与 exec 层都可导入"。

**对 Agora 的用法**：M2 代码沙盒直接采用这套值类型作为 `execute_code` 工具的请求/响应契约（`{code, isolation, limits} -> {stdout, stderr, exit_code, test_results}`），沙箱后端先做 application 级（路径+deny 规则），后续接容器。

---

## 3. B 类：模式借鉴，按 Agora 架构重写（中价值）

### 3.1 三层记忆（`services/memory/`，6738 行）—— 抄设计不抄代码

**设计（值得完整照搬）**：
- **L1**：追加式事件流（`trace/<surface>/<date>.jsonl`）——Agora 的 `history/{ts}.json` 就是 L1，只是没被消费
- **L2**：按 surface 的事实摘要（`.md`）——学完一个节点，LLM 写一段"该学习者在此节点的事实"
- **L3**：跨面综合（profile / recent / scope / preferences 四个槽）——学习者画像
- **核心原则**："L2 引用 L1、L3 引用 L2，档案中没有任何不可追溯的内容" + "刻意非隐藏向量库"（文件式、可读可审计）

**为何不抄代码**：consolidator 依赖他们的 Document/ops/路径服务抽象（asyncio + 上下文变量 per-user 隔离）。Agora 按同模式自己写：`agora/kernel/memory/` + 3 个 LLM 提示词（consolidate 到 L2、合成到 L3），复用现有 `llm.py`，30 分钟内出第一版。**这是 Agora 行动清单第 1 条（跨会话记忆）的直接施工图。**

### 3.2 `learning/storage.py`（1013 行）—— LearningProgress 模型裁剪

**借鉴**：`LearningProgress` 数据结构（mastery_levels / qualitative_mastery / repetition_state / review_tasks）映射为 Agora `room.json` 的扩展字段。不抄实现（他们的存储是 asyncio + 分层文件），抄字段设计。

### 3.3 `skill` 系统（2487 行）—— SKILL.md 规范

**借鉴**：`SKILL.md`（仓库根目录自带 8.5KB 示例）——"模型按需读取的剧本"。Agora 的蓝图/阶段协议本质就是教学法剧本，可统一为 `AGORA_SKILL.md` 格式：`frontmatter（名称/领域/知识结构/推进模型）+ 正文（协议与指南）`。EduHub 市场模式（hub.py，1005 行）暂不抄代码，但市场形态就是 Agora 蓝图生态的终局。

---

## 4. C 类：不建议吸纳（明确不做）

| 组件 | 行数 | 不吸纳理由 |
|---|---|---|
| `core/agentic/`（loop/tool_dispatch/labeled_step） | 2757 | 为通用 agent 设计；Agora 的 MessageBus 三 Agent 已满足教学场景，移植引入 asyncio 撕裂 |
| `services/llm/provider_core/` | 10692 | Agora `llm.py` 已覆盖 deepseek/openai/ollama/mock + thinking 模式，够用 |
| `services/rag/` 全家桶 | ~1.5 万 | 军备竞赛，Agora 不追 |
| `book/`、`co_writer/`、`partners/`、`multi_user/` | — | 与 Agora 蓝图无关 |
| `services/sandbox/` 后端实现（backends/runner） | ~800 | 依赖容器编排，Agora M2 先做 application 级 |

---

## 5. 落地路线图（按价值/成本排序）

| 优先级 | 动作 | 来源 | 成本 | 收益 |
|---|---|---|---|---|
| P0 | 蓝图节点加 `knowledge_type`，CONCEPT/DESIGN 走 LLM 定性门控 | policy.py 思想 | 1-2 天 | 解决 keyword 判分 stub 的一半 + 掌握判定更可信 |
| P0 | `mastery.py`（近因加权+置信上限）作为 BKT 的并行策略进 Harness 对比 | 直接移植核心函数 | 0.5 天 | 教学法数学可替换、可证伪 |
| P0 | 三层记忆 L1→L2→L3（文件式，consolidator 用 Agora 自己的 LLM 调用） | memory 设计照搬 | 2-3 天 | Agora 最大短板补上，愿景"OS 记得"落地 |
| P1 | 间隔复习进 interleaved 推进 | scheduler.py 表 | 0.5-1 天 | 英语口语房间遗忘曲线正规化 |
| P1 | M2 沙盒 spec（IsolationLevel/ResourceLimits）作 execute_code 契约 | 直接采用值类型 | 并入 M2 | 沙盒安全模型一步到位 |
| P2 | SKILL.md 统一蓝图格式 + NOTICE 登记 | 规范借鉴 | 1 天 | 为蓝图生态/市场铺路 |

**合规动作**：吸纳任何代码/设计后，新增 `docs/NOTICE.md`：注明来源 `HKUDS/DeepTutor (Apache-2.0)`、条目、日期；文件头加来源注释。

---

## 6. 结论

1. **许可证完全可行**：Apache 2.0 无传染性，Agora 可以放心吸纳，只需 NOTICE 登记。
2. **直接可移植的核心资产**集中在 `deeptutor/learning/`（7401 行里约 500 行纯逻辑可抄：mastery/policy/scheduler 的决策部分）和 `sandbox/spec.py`——**这些恰好全是"教学法数学 + 学习调度"，与 Agora 的框架服务是同类物，是最高杠杆的借鉴**。
3. **最大的设计级借鉴是三层记忆**：DeepTutor 用论文+口碑双重验证了"文件式可审计记忆"是个性化辅导的刚需，Agora 的记忆现状（进程内 BKT + 不重放 history）按它的设计重写即可，不抄代码抄蓝图。
4. **明确不碰**：agent 循环、LLM 提供商层、RAG、IM/Book/CoWriter——那是它 20 万行的护城河，也是 Agora 不需要的包袱。
5. **一句话**：Agora 吸纳 DeepTutor 的最佳姿势不是"借鉴功能"，而是"采纳它验证过的教学法数学（知识类型门控 + 近因加权 + 间隔复习）与记忆蓝图，补上自己的短板，同时把 DeepTutor 没有的（方法论框架 + 偏离审计 + Harness 教学质量评测）做到极致"。
