"""方法论框架服务（Methodology Framework Service）

OS 的核心产出：让模型知道「怎么帮助用户学习」。

设计哲学（与旧状态机护栏的根本区别）：
- 旧：状态机替模型做决定，模型不能越界（限制）
- 新：框架给模型推荐流程与方法论，模型自由执行，偏离需报告原因（赋能）

本模块是纯代码（零 LLM 依赖），产出三类东西：
1. STAGE_PROTOCOLS — 每个教学阶段的方法论协议（推荐动作 / 成功信号 / 允许偏离）
2. DOMAIN_GUIDES    — 领域异质性 → 教学策略指南（由蓝图声明字段映射）
3. FrameworkContext — 每回合组装：阶段协议 + 领域指南 + 学习者状态 + 偏离历史
   → 渲染为文本注入 Agent 的 system prompt，模型每回合从 OS 拉取方法论片段

偏离协议：默认按推荐阶段行动；如模型判断需要偏离，必须先调用
report_deviation(reason, target) 工具说明原因与期望调整，再由 apply_deviation()
决定是否真正调整状态机。偏离会被记录进 history 与 Harness 指标，供评估。
"""

from dataclasses import dataclass, field
from typing import Optional, Union

from agora.models import (
    LearningStage, KnowledgeStructure, ProgressionModel,
)
from agora.kernel.state_machine import StateMachine
from agora.kernel.scheduler import SpacedRepetitionScheduler


# ═══════════════════════════════════════════════════
# 1. 阶段协议：每个教学阶段，模型应该怎么做
# ═══════════════════════════════════════════════════

@dataclass
class StageProtocol:
    stage: LearningStage
    label: str                              # 阶段中文名
    recommended_actions: list[str]          # 本阶段的推荐动作
    success_signals: list[str]              # 本阶段完成的信号（供模型自评）
    allowed_deviations: list[str]           # 什么情况下允许偏离


STAGE_PROTOCOLS: dict[LearningStage, StageProtocol] = {
    LearningStage.CONCEPT: StageProtocol(
        stage=LearningStage.CONCEPT,
        label="概念讲解",
        recommended_actions=[
            "先建立与已有知识的连接，再引入新概念",
            "用一个直观比喻或生活例子锚定核心思想",
            "明确本阶段学习目标，让学习者知道要学什么",
            "结尾用一个小问题检查学习者是否抓住核心",
        ],
        success_signals=[
            "学习者能用自己的话复述核心概念",
            "学习者能指出概念与已知知识的联系",
        ],
        allowed_deviations=[
            "BKT 显示该知识点已掌握：可跳过概念直接进入练习",
            "学习者前置知识薄弱：先补前置概念再讲新内容",
            "学习者已展示充分理解：可提前进入例题示范",
        ],
    ),
    LearningStage.EXAMPLE: StageProtocol(
        stage=LearningStage.EXAMPLE,
        label="例题示范",
        recommended_actions=[
            "完整示范一个典型例题，展示解题全过程",
            "出声思考：把每一步的『为什么』讲出来，不只是『怎么做』",
            "指出该题最常见的错误路径",
        ],
        success_signals=[
            "学习者能解释例题每一步的意图",
            "学习者能说出该题易错点",
        ],
        allowed_deviations=[
            "概念尚未建立（学习者无法理解例子）：回到概念讲解",
            "学习者要求更多例子：可补充一个变式",
        ],
    ),
    LearningStage.GUIDED_HINT: StageProtocol(
        stage=LearningStage.GUIDED_HINT,
        label="你做我评·提示",
        recommended_actions=[
            "先调用 evaluate_answer 评估回答，再决定引导强度",
            "只给 1-2 句简短提示，不直接给答案",
            "以提问结尾，让学习者说出下一步",
        ],
        success_signals=[
            "学习者说出关键下一步",
            "评估结果显示缺失概念在减少",
        ],
        allowed_deviations=[
            "学习者连续失败 ≥2 次且情绪受挫：降低难度或建议短暂休息",
            "评估显示已完全掌握：可提前进入总结",
        ],
    ),
    LearningStage.GUIDED_DECOMPOSE: StageProtocol(
        stage=LearningStage.GUIDED_DECOMPOSE,
        label="你做我评·拆解",
        recommended_actions=[
            "把问题拆成 2-3 个子问题，一次只确认一个",
            "明确指出学习者漏掉的概念",
            "每个子问题都用小步骤引导，不用大跳跃",
        ],
        success_signals=[
            "学习者逐个完成子问题",
            "评估结果显示缺失概念在减少",
        ],
        allowed_deviations=[
            "拆解后仍完全卡住：回到例题示范复习同类题",
            "学习者情绪崩溃：切换策略，先重建信心",
        ],
    ),
    LearningStage.GUIDED_PATH: StageProtocol(
        stage=LearningStage.GUIDED_PATH,
        label="你做我评·给思路",
        recommended_actions=[
            "给出完整的解题思路框架（不直接给答案）",
            "让学习者按框架自己执行计算/推理",
            "最后一步确认：学习者能否独立复述思路",
        ],
        success_signals=[
            "学习者按框架独立完成题目",
            "学习者能解释为什么这个思路有效",
        ],
        allowed_deviations=[
            "思路给了仍做不对：回退到例题示范，降低题目难度",
            "学习者是粗心错误而非概念错误：只指出错误位置，不重讲",
        ],
    ),
    LearningStage.SUMMARY: StageProtocol(
        stage=LearningStage.SUMMARY,
        label="总结",
        recommended_actions=[
            "回顾本阶段核心要点与常见误区",
            "布置一个提取练习（让学习者主动回忆，而非再读一遍）",
            "预告下一节点，建立连续性",
        ],
        success_signals=[
            "学习者能主动回忆出 ≥2 个要点",
            "学习者知道下一节点学什么",
        ],
        allowed_deviations=[
            "本节点未真正掌握：不推进，安排复习",
        ],
    ),
}


# ═══════════════════════════════════════════════════
# 2. 领域指南：蓝图声明字段 → 教学策略
# ═══════════════════════════════════════════════════

@dataclass
class DomainGuide:
    knowledge_structure: str
    progression_model: str
    teaching_notes: list[str]               # 该领域的方法论要点
    progression_notes: list[str]            # 节点间推进的策略要点


DOMAIN_GUIDES: dict[KnowledgeStructure, list[str]] = {
    KnowledgeStructure.LAYERED: [
        "层垒式结构：知识严格前置依赖，新概念必须建立在已掌握概念之上",
        "每讲一个新概念，先确认前置概念掌握度（参考 BKT）",
        "用『这建立在 X 之上』的句式明确知识连接",
    ],
    KnowledgeStructure.NARRATIVE: [
        "叙事网结构：知识是时间线 + 因果链",
        "用故事线组织内容，强调事件之间的因果关系",
        "允许按兴趣跳转，但关键因果节点要反复锚定",
    ],
    KnowledgeStructure.SPIRAL: [
        "螺旋式结构：同一概念会多次返回，每次加深一层",
        "不要怕重复——重复是本领域的教学设计，不是失误",
        "每次返回时先激活上次的记忆（提取练习），再加深",
    ],
    KnowledgeStructure.IMMERSION: [
        "浸泡式结构：高频复现 + 技能自动化（如语言口语）",
        "重流利度与反应速度，容忍小错误",
        "练习应模拟真实使用场景，而非孤立的语法点",
    ],
}

PROGRESSION_GUIDES: dict[ProgressionModel, list[str]] = {
    ProgressionModel.LINEAR: [
        "线性推进：掌握当前节点才能解锁下一个",
        "本节点学习结束时，确保学习者达到掌握阈值再进入下一节点",
    ],
    ProgressionModel.INTERLEAVED: [
        "交错推进：本节点可能是复习节点，重点是查漏补缺",
        "练习时混入已学主题（交错练习），强化区分与记忆",
        "若本节点掌握度已高，把时间花在最弱主题上",
    ],
    ProgressionModel.ITERATIVE: [
        "迭代推进：允许推翻重来，写作等领域的正常过程",
        "鼓励重构与回退，把反馈作为迭代依据",
    ],
    ProgressionModel.NETWORKED: [
        "网状推进：无固定顺序，按依赖与兴趣跳转",
        "每次进入新节点，先明确它与已学节点的连接",
    ],
}


# ═══════════════════════════════════════════════════
# 3. 偏离协议
# ═══════════════════════════════════════════════════

# 偏离目标白名单（模型在 report_deviation 的 target 字段中使用）
DEVIATION_TARGETS = {
    "reteach_concept": "回到概念讲解",
    "reteach_example": "回到例题示范复习",
    "advance": "提前进入总结/下一节点",
    "stay": "停留在当前阶段",
}
DEVIATION_STAY = "stay"  # 哨兵：不推进也不跳转


def resolve_deviation_target(target: str) -> Optional[Union[LearningStage, str]]:
    """把偏离目标字符串解析为可执行的动作。

    Returns:
        LearningStage — 强制跳转到该阶段
        DEVIATION_STAY — 停留在当前阶段（不推进）
        None — 目标无效（只记录，不调整状态机）
    """
    mapping = {
        "reteach_concept": LearningStage.CONCEPT,
        "reteach_example": LearningStage.EXAMPLE,
        "advance": LearningStage.SUMMARY,
    }
    if target == DEVIATION_STAY:
        return DEVIATION_STAY
    return mapping.get(target)


def apply_deviation(sm: StateMachine, deviation: Optional[dict]) -> tuple[bool, Optional[str]]:
    """按偏离报告调整状态机。

    默认流程仍由状态机推进；偏离只在模型显式报告且目标合法时覆盖默认推进。

    Args:
        sm: 状态机（回合前已恢复现场）
        deviation: 模型报告的偏离 {agent, reason, target}

    Returns:
        (是否应用了偏离, 解析后的目标描述)
    """
    if not deviation:
        return False, None
    target = deviation.get("target", "")
    resolved = resolve_deviation_target(target)
    if resolved == DEVIATION_STAY:
        return True, "stay"
    if isinstance(resolved, LearningStage):
        sm.force_stage(resolved)
        return True, resolved.value
    return False, None


# ═══════════════════════════════════════════════════
# 4. 上下文组装与渲染
# ═══════════════════════════════════════════════════

@dataclass
class LearnerState:
    """给模型看的学习者状态快照"""
    node_index: int
    total_nodes: int
    node_stage: str                 # 当前节点名
    learning_stage: str             # 当前教学阶段
    retry_count: int
    max_retries: int
    mastery: dict[str, float] = field(default_factory=dict)     # keyword → 掌握度
    visits: list[int] = field(default_factory=list)             # 各节点访问次数
    next_review: dict[str, int] = field(default_factory=dict)   # 各节点距下次复习的天数（间隔复习调度；数据拿不到就空）


@dataclass
class FrameworkContext:
    """一个回合的完整框架上下文（OS 提供给模型的方法论片段）"""
    stage_protocol: StageProtocol
    domain_guide: DomainGuide
    learner: LearnerState
    deviation_history: list[dict] = field(default_factory=list)  # 本房间此前的偏离


def build_framework_context(
    blueprint: dict,
    room,
    sm: StateMachine,
    bkt,
    deviation_history: list[dict] | None = None,
) -> FrameworkContext:
    """组装一回合的框架上下文。blueprint 为 fs.load_blueprint() 的原始 dict。"""
    nodes = blueprint.get("pedagogy_flow", [])
    node_idx = min(room.current_stage, max(0, len(nodes) - 1))
    node_raw = nodes[node_idx] if nodes else {}
    keywords = node_raw.get("keywords", []) or []

    stage = sm.current
    protocol = STAGE_PROTOCOLS.get(stage, STAGE_PROTOCOLS[LearningStage.CONCEPT])

    # 领域指南：声明字段 → 教学策略
    ks_raw = blueprint.get("knowledge_structure", "layered")
    pm_raw = blueprint.get("progression_model", "linear")
    try:
        ks = KnowledgeStructure(ks_raw)
    except ValueError:
        ks = KnowledgeStructure.LAYERED
    try:
        pm = ProgressionModel(pm_raw)
    except ValueError:
        pm = ProgressionModel.LINEAR
    guide = DomainGuide(
        knowledge_structure=ks.value,
        progression_model=pm.value,
        teaching_notes=DOMAIN_GUIDES.get(ks, []),
        progression_notes=PROGRESSION_GUIDES.get(pm, []),
    )

    # 学习者状态：BKT 掌握度优先取追踪器实况，其次取房间快照
    mastery: dict[str, float] = {}
    for kw in keywords:
        p = bkt.mastery_level(kw) if bkt else 0.0
        if bkt and kw not in getattr(bkt, "points", {}):
            p = (room.bkt_scores or {}).get(kw, 0.0)
        mastery[kw] = round(p, 3)

    # 间隔复习：各节点距下次复习的天数（按知识类型取间隔序列；能算就算）
    scheduler = SpacedRepetitionScheduler()
    next_review: dict[str, int] = {}
    visits = list(room.node_visits or [])
    for i, nd in enumerate(nodes):
        v = visits[i] if i < len(visits) else 0
        kt = nd.get("knowledge_type", "concept")
        next_review[nd.get("stage", f"node{i}")] = scheduler.next_interval_days(v, kt)

    learner = LearnerState(
        node_index=room.current_stage,
        total_nodes=len(nodes),
        node_stage=node_raw.get("stage", ""),
        learning_stage=stage.value,
        retry_count=sm.retry_count,
        max_retries=sm.max_retries,
        mastery=mastery,
        visits=list(room.node_visits or []),
        next_review=next_review,
    )

    return FrameworkContext(
        stage_protocol=protocol,
        domain_guide=guide,
        learner=learner,
        deviation_history=list(deviation_history or []),
    )


def render_framework(ctx: FrameworkContext) -> str:
    """把框架上下文渲染为注入模型 system prompt 的文本片段。"""
    p = ctx.stage_protocol
    g = ctx.domain_guide
    l = ctx.learner

    lines = [
        "【方法论框架 · OS 提供】",
        f"当前阶段：{p.label}（{p.stage.value}）｜重试 {l.retry_count}/{l.max_retries}",
        "",
        "偏离协议：默认按推荐阶段行动。如你判断学习者需要偏离推荐流程，",
        "必须先调用 report_deviation(reason=原因, target=期望调整) 说明，收到确认后再行动。",
        f"target 可选值：{', '.join(f'{k}({v})' for k, v in DEVIATION_TARGETS.items())}",
        "",
        f"推荐动作（{p.stage.value}）：",
    ]
    lines += [f"  - {a}" for a in p.recommended_actions]
    lines += ["", "成功信号："]
    lines += [f"  - {s}" for s in p.success_signals]
    lines += ["", "允许偏离的情形："]
    lines += [f"  - {d}" for d in p.allowed_deviations]

    lines += ["", f"领域指南（{l.node_stage} ｜ {g.knowledge_structure} / {g.progression_model}）："]
    lines += [f"  - {n}" for n in g.teaching_notes]
    lines += [f"  - {n}" for n in g.progression_notes]

    lines += ["", f"学习者状态：节点 {l.node_index + 1}/{l.total_nodes}「{l.node_stage}」"]
    if l.mastery:
        mastery_str = " / ".join(f"{k} {v:.2f}" for k, v in l.mastery.items())
        lines.append(f"  知识点掌握度：{mastery_str}")
    if l.visits and len(l.visits) == l.total_nodes:
        lines.append(f"  各节点访问次数：{l.visits}")
    if l.next_review:
        review_str = " / ".join(f"{k} {v}天" for k, v in l.next_review.items())
        lines.append(f"  各节点距下次复习：{review_str}")
    if ctx.deviation_history:
        lines.append(f"  本房间此前偏离 {len(ctx.deviation_history)} 次（最近一次：{ctx.deviation_history[-1].get('reason', '')[:60]}）")

    return "\n".join(lines)
