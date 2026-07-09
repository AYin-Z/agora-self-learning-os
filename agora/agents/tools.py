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
        description="评估学生回答的正确性和完整性",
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
