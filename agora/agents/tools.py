"""
Agent 工具集

每个工具是一个 Tool 对象，包含 name/description/parameters/handler。
Agent 可通过 function calling 调用这些工具。
"""

from agora.agents.base import Tool


# ── 主教工具 ──

def search_knowledge_handler(query: str, domain: str = "") -> dict:
    """
    搜索知识库（当前为 stub，LLM 接入后可对接向量检索 / web search）。
    """
    return {
        "query": query,
        "domain": domain,
        "results": [
            {"title": f"关于 {query} 的权威资料", "source": "内置知识库", "snippet": "当前为离线模式，建议参考 blueprint 中指定的 fixed_content。"}
        ],
        "note": "Phase 2 将接入向量检索和联网搜索",
    }


def summarize_stage_handler(stage_name: str, objectives: list, keywords: list) -> dict:
    """生成阶段总结"""
    return {
        "stage": stage_name,
        "summary": f"已完成「{stage_name}」的学习，掌握 {len(objectives)} 个目标",
        "key_takeaways": objectives,
        "next_preview": "下一阶段即将到来",
    }


def update_blueprint_handler(stage_index: int, adjustment: str) -> dict:
    """动态调整学习路径"""
    return {"updated": True, "stage_index": stage_index, "adjustment": adjustment}


# ── 助教工具 ──

def evaluate_answer_handler(student_answer: str, expected_concepts: list) -> dict:
    """
    评估学生回答。
    返回 correctness (0-1) 和 missing_concepts。
    """
    answer_lower = student_answer.lower()
    found = [c for c in expected_concepts if c.lower() in answer_lower]
    missing = [c for c in expected_concepts if c.lower() not in answer_lower]

    if len(found) == 0:
        return {"correctness": 0.0, "found": [], "missing": expected_concepts, "hint": "完全偏离，需要从基础概念重新引导"}
    elif len(missing) == 0:
        return {"correctness": 1.0, "found": found, "missing": [], "hint": "回答完整，可以推进"}
    else:
        score = len(found) / len(expected_concepts)
        return {"correctness": score, "found": found, "missing": missing, "hint": f"部分正确，缺少：{', '.join(missing)}"}


def mastery_assess_handler(explanation: str, concept: str) -> dict:
    """
    定性门控：评估学习者对概念的解释质量（Feynman 式）。

    与 evaluate_answer（定量门控，MEMORY/PROCEDURE 节点用）并存：
    CONCEPT/DESIGN 节点由助教优先调用本工具，判断「学习者能否用自己的话
    讲清楚概念」，而非机械核对关键词。

    当前为确定性 stub：用概念关键词命中率近似解释质量（命中 ≥ 一半 →
    correctness ≥ 0.8）。Phase 2 将替换为 LLM-as-judge（把 explanation 与
    concept 交给判分模型，输出 {correctness, quality, feedback}）。

    Returns:
        {correctness: 0-1, quality: high|medium|low, feedback: str,
         found: list, missing: list}
    """
    import re
    explanation = (explanation or "").strip()
    concept = (concept or "").strip()
    # 从 concept 参数切出关键词（兼容逗号/顿号/空格分隔，如 "极限、趋近、ε-δ"）
    concepts = [c for c in re.split(r"[,，、\s]+", concept) if c]

    if not concepts:
        # 无关键词可核对：退化为「解释篇幅」启发（极简兜底，正常蓝图都有关键词）
        correctness = round(min(1.0, len(explanation) / 60.0), 3) if explanation else 0.0
        quality = "high" if correctness >= 0.8 else ("medium" if correctness >= 0.5 else "low")
        feedback = "解释较完整。" if quality == "high" else (
            "解释不够，请用自己的话更完整地说明这个概念的来龙去脉。"
        )
        return {
            "correctness": correctness, "quality": quality,
            "feedback": feedback, "found": [], "missing": [],
        }

    expl_lower = explanation.lower()
    found = [c for c in concepts if c.lower() in expl_lower]
    missing = [c for c in concepts if c.lower() not in expl_lower]
    hit_rate = len(found) / len(concepts)

    # 解释过短（不成句）直接降档：一句话回答不算「解释清楚」
    if len(explanation) < 10:
        return {
            "correctness": round(min(0.4, hit_rate * 0.4), 3),
            "quality": "low",
            "feedback": "解释过短，请用完整的句子、用自己的话讲清楚这个概念的来龙去脉。",
            "found": found, "missing": missing,
        }

    # 关键词命中率 → correctness：命中 ≥ 一半 → 0.8 以上；全命中 → 1.0
    if hit_rate >= 0.5:
        correctness = 0.8 + 0.2 * (hit_rate - 0.5) / 0.5
    else:
        correctness = 0.8 * hit_rate / 0.5
    correctness = round(min(1.0, max(0.0, correctness)), 3)

    quality = "high" if correctness >= 0.8 else ("medium" if correctness >= 0.5 else "low")
    if quality == "high":
        feedback = "解释抓住了概念核心，可以推进。"
    elif quality == "medium":
        feedback = f"解释部分到位，还缺少：{'、'.join(missing[:3])}。请再试着用自己的话讲清楚。"
    else:
        feedback = f"解释偏离或过于简略，漏掉了：{'、'.join(missing[:3])}。回到概念讲解重新建立理解。"

    return {
        "correctness": correctness, "quality": quality,
        "feedback": feedback, "found": found, "missing": missing,
    }


def decompose_problem_handler(problem: str, concepts: list) -> dict:
    """将复杂问题拆解为子步骤"""
    if not concepts:
        concepts = ["理解题意", "选择方法", "执行计算", "验证结果"]
    return {
        "problem": problem,
        "steps": [{"step": i + 1, "description": c, "goal": f"完成 {c}"} for i, c in enumerate(concepts)],
    }


# ── 学伴工具 ──

def record_highlight_handler(stage_name: str, achievement: str) -> dict:
    """记录高光时刻"""
    return {"recorded": True, "stage": stage_name, "achievement": achievement, "message": "🌟 高光时刻已记录"}


def analyze_emotion_handler(user_message: str, retry_count: int) -> dict:
    """分析学生情绪状态"""
    msg = user_message.lower()
    frustration_signals = ["不会", "不懂", "太难", "放弃", "烦", "累", "不知道"]
    is_frustrated = any(s in msg for s in frustration_signals)

    if retry_count >= 3:
        return {"emotion": "highly_frustrated", "confidence": 0.9, "suggestion": "建议休息"}
    elif is_frustrated:
        return {"emotion": "frustrated", "confidence": 0.7, "suggestion": "给予鼓励，降低难度"}
    elif retry_count >= 1:
        return {"emotion": "struggling", "confidence": 0.5, "suggestion": "继续引导"}
    else:
        return {"emotion": "neutral", "confidence": 0.6, "suggestion": "正常教学"}


# ── 框架工具（方法论框架服务提供） ──

def report_deviation_handler(reason: str, target: str = "") -> dict:
    """
    向 OS 报告教学流程偏离。

    框架默认按推荐阶段行动；如模型判断学习者需要偏离推荐流程
    （例如回到例题复习、提前进入总结），必须调用本工具说明原因，
    OS 记录后由状态机决定是否真正调整。
    """
    return {
        "recorded": True,
        "reason": reason,
        "target": target,
        "guidance": "偏离已记录。你可以按你的计划行动，OS 会评估本次偏离是否合理。",
    }


# ── 工具注册表 ──

ARCHITECT_TOOLS = [
    Tool(
        name="search_knowledge",
        description="搜索知识库获取权威资料",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词"},
                "domain": {"type": "string", "description": "领域名称，如 Calculus"},
            },
            "required": ["query"],
        },
        handler=search_knowledge_handler,
    ),
    Tool(
        name="summarize_stage",
        description="生成当前阶段的总结",
        parameters={
            "type": "object",
            "properties": {
                "stage_name": {"type": "string", "description": "阶段名称"},
                "objectives": {"type": "array", "items": {"type": "string"}, "description": "学习目标列表"},
                "keywords": {"type": "array", "items": {"type": "string"}, "description": "关键词列表"},
            },
            "required": ["stage_name", "objectives"],
        },
        handler=summarize_stage_handler,
    ),
    Tool(
        name="report_deviation",
        description="向 OS 报告教学流程偏离（先说明原因，再按你的计划行动）",
        parameters={
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "偏离原因（必填）"},
                "target": {"type": "string", "description": "期望调整: reteach_concept / reteach_example / advance / stay"},
            },
            "required": ["reason"],
        },
        handler=report_deviation_handler,
    ),
    Tool(
        name="update_blueprint",
        description="动态调整学习路径",
        parameters={
            "type": "object",
            "properties": {
                "stage_index": {"type": "integer", "description": "阶段索引"},
                "adjustment": {"type": "string", "description": "调整说明"},
            },
            "required": ["stage_index", "adjustment"],
        },
        handler=update_blueprint_handler,
    ),
]

COACH_TOOLS = [
    Tool(
        name="evaluate_answer",
        description="评估学生回答的正确性和完整性（MEMORY/PROCEDURE 节点的定量门控）",
        parameters={
            "type": "object",
            "properties": {
                "student_answer": {"type": "string", "description": "学生的完整回答"},
                "expected_concepts": {"type": "array", "items": {"type": "string"}, "description": "期望包含的概念"},
            },
            "required": ["student_answer", "expected_concepts"],
        },
        handler=evaluate_answer_handler,
    ),
    Tool(
        name="mastery_assess",
        description="定性门控：评估学习者对概念的解释质量（Feynman 式，CONCEPT/DESIGN 节点用）。返回 correctness/quality/feedback",
        parameters={
            "type": "object",
            "properties": {
                "explanation": {"type": "string", "description": "学习者对概念的解释（用自己的话，Feynman 式）"},
                "concept": {"type": "string", "description": "要评估的概念（可含多个关键词，用逗号/顿号分隔）"},
            },
            "required": ["explanation", "concept"],
        },
        handler=mastery_assess_handler,
    ),
    Tool(
        name="report_deviation",
        description="向 OS 报告教学流程偏离（先说明原因，再按你的计划行动）",
        parameters={
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "偏离原因（必填）"},
                "target": {"type": "string", "description": "期望调整: reteach_concept / reteach_example / advance / stay"},
            },
            "required": ["reason"],
        },
        handler=report_deviation_handler,
    ),
    Tool(
        name="decompose_problem",
        description="将复杂问题拆解为可管理的子步骤",
        parameters={
            "type": "object",
            "properties": {
                "problem": {"type": "string", "description": "问题描述"},
                "concepts": {"type": "array", "items": {"type": "string"}, "description": "相关概念/步骤"},
            },
            "required": ["problem"],
        },
        handler=decompose_problem_handler,
    ),
]

COMPANION_TOOLS = [
    Tool(
        name="record_highlight",
        description="记录学生的学习高光时刻",
        parameters={
            "type": "object",
            "properties": {
                "stage_name": {"type": "string", "description": "阶段名称"},
                "achievement": {"type": "string", "description": "成就描述"},
            },
            "required": ["stage_name", "achievement"],
        },
        handler=record_highlight_handler,
    ),
    Tool(
        name="analyze_emotion",
        description="分析学生当前的情绪状态",
        parameters={
            "type": "object",
            "properties": {
                "user_message": {"type": "string", "description": "用户消息"},
                "retry_count": {"type": "integer", "description": "当前重试次数"},
            },
            "required": ["user_message", "retry_count"],
        },
        handler=analyze_emotion_handler,
    ),
]
