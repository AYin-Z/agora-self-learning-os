"""Blueprint 解析与验证"""

import yaml
from pathlib import Path
from typing import Optional
from agora.models import (
    Blueprint, BlueprintNode, InteractionMode,
    KnowledgeStructure, KnowledgeType, ProgressionModel,
)


# 合法的交互模式值
VALID_MODES = {m.value for m in InteractionMode}
VALID_KNOWLEDGE_STRUCTURES = {k.value for k in KnowledgeStructure}
VALID_PROGRESSION_MODELS = {p.value for p in ProgressionModel}
VALID_KNOWLEDGE_TYPES = {k.value for k in KnowledgeType}

# 必须的 top-level 字段
REQUIRED_FIELDS = {"domain", "pedagogy_flow"}

# 每个 pedagogy_flow 节点必须的字段
REQUIRED_NODE_FIELDS = {"stage"}

# guardrails 默认值
DEFAULT_GUARDRAILS = {
    "max_retries": 3,
    "min_session_time": 5,
}


def parse_blueprint(yaml_path: Path) -> Blueprint:
    """从 YAML 文件解析并验证 Blueprint"""
    raw = yaml.safe_load(yaml_path.read_text())
    return validate_blueprint(raw)


def parse_blueprint_str(yaml_str: str) -> Blueprint:
    """从 YAML 字符串解析并验证"""
    raw = yaml.safe_load(yaml_str)
    return validate_blueprint(raw)


def validate_blueprint(raw: dict) -> Blueprint:
    """验证 raw dict 并返回 Blueprint 对象"""
    errors = []

    # 检查必须字段
    missing = REQUIRED_FIELDS - set(raw.keys())
    if missing:
        errors.append(f"缺少必须字段: {', '.join(missing)}")

    if "pedagogy_flow" not in raw or not isinstance(raw["pedagogy_flow"], list):
        errors.append("pedagogy_flow 必须是一个非空列表")
    else:
        for i, node in enumerate(raw["pedagogy_flow"]):
            if not isinstance(node, dict):
                errors.append(f"pedagogy_flow[{i}] 不是字典")
                continue
            node_missing = REQUIRED_NODE_FIELDS - set(node.keys())
            if node_missing:
                errors.append(f"pedagogy_flow[{i}] 缺少字段: {', '.join(node_missing)}")
            mode = node.get("interaction_mode", "text")
            if mode not in VALID_MODES:
                errors.append(f"pedagogy_flow[{i}].interaction_mode='{mode}' 无效，有效值: {VALID_MODES}")
            # 校验可选的 knowledge_type（缺省合法，默认 concept）
            kt = node.get("knowledge_type")
            if kt is not None and kt not in VALID_KNOWLEDGE_TYPES:
                errors.append(
                    f"pedagogy_flow[{i}].knowledge_type='{kt}' 无效，"
                    f"有效值: {sorted(VALID_KNOWLEDGE_TYPES)}"
                )

    # 校验领域异质性声明（可选字段，缺省合法）
    ks = raw.get("knowledge_structure")
    if ks is not None and ks not in VALID_KNOWLEDGE_STRUCTURES:
        errors.append(f"knowledge_structure='{ks}' 无效，有效值: {VALID_KNOWLEDGE_STRUCTURES}")
    pm = raw.get("progression_model")
    if pm is not None and pm not in VALID_PROGRESSION_MODELS:
        errors.append(f"progression_model='{pm}' 无效，有效值: {VALID_PROGRESSION_MODELS}")

    if errors:
        raise ValueError("\n".join(errors))

    # 构建 Blueprint
    nodes = []
    for node in raw.get("pedagogy_flow", []):
        nodes.append(BlueprintNode(
            stage=node["stage"],
            fixed_content=node.get("fixed_content", ""),
            interaction_mode=node.get("interaction_mode", "text"),
            keywords=node.get("keywords", []),
            objectives=node.get("objectives", []),
            # 可选字段，缺省由模型默认值兜底（concept）
            knowledge_type=node.get("knowledge_type", "concept"),
        ))

    guardrails = {**DEFAULT_GUARDRAILS, **raw.get("guardrails", {})}

    bp = Blueprint(
        domain=raw["domain"],
        description=raw.get("description", ""),
        pedagogy_flow=nodes,
        guardrails=guardrails,
    )
    # 仅在显式声明时覆盖默认（layered/linear），保证旧蓝图向后兼容
    if raw.get("knowledge_structure") is not None:
        bp.knowledge_structure = KnowledgeStructure(raw["knowledge_structure"])
    if raw.get("progression_model") is not None:
        bp.progression_model = ProgressionModel(raw["progression_model"])

    return bp
