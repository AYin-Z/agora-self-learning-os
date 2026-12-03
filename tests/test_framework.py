"""方法论框架服务验证：阶段协议完备性 + 领域指南覆盖 + 偏离协议 + 端到端集成

跑法：PYTHONPATH=. python tests/test_framework.py
"""
from pathlib import Path

from agora.kernel.framework import (
    STAGE_PROTOCOLS, DOMAIN_GUIDES, PROGRESSION_GUIDES,
    build_framework_context, render_framework,
    resolve_deviation_target, apply_deviation, DEVIATION_STAY,
)
from agora.kernel.blueprint import parse_blueprint
from agora.kernel.state_machine import StateMachine
from agora.kernel.bkt import BKTTracker
from agora.models import (
    LearningStage, KnowledgeStructure, ProgressionModel,
)

BP_DIR = Path(__file__).parent.parent / "blueprints"


def test_stage_protocols_complete():
    """6 个教学阶段都有协议，且推荐动作/成功信号/允许偏离非空"""
    for stage in LearningStage:
        proto = STAGE_PROTOCOLS.get(stage)
        assert proto is not None, f"{stage} 缺少协议"
        assert proto.recommended_actions, f"{stage} 推荐动作为空"
        assert proto.success_signals, f"{stage} 成功信号为空"
        assert proto.allowed_deviations, f"{stage} 允许偏离为空"
    print("  ✅ 6 个阶段协议完备")


def test_domain_guides_cover_all_declarations():
    """领域指南覆盖全部蓝图声明字段取值"""
    for ks in KnowledgeStructure:
        assert DOMAIN_GUIDES.get(ks), f"knowledge_structure={ks} 缺指南"
    for pm in ProgressionModel:
        assert PROGRESSION_GUIDES.get(pm), f"progression_model={pm} 缺指南"
    print("  ✅ 领域指南覆盖 4×4 声明组合")


def test_resolve_deviation_target():
    """偏离目标解析：合法目标映射、stay 哨兵、非法目标返回 None"""
    assert resolve_deviation_target("reteach_example") == LearningStage.EXAMPLE
    assert resolve_deviation_target("reteach_concept") == LearningStage.CONCEPT
    assert resolve_deviation_target("advance") == LearningStage.SUMMARY
    assert resolve_deviation_target("stay") == DEVIATION_STAY
    assert resolve_deviation_target("") is None
    assert resolve_deviation_target("随便跳") is None
    print("  ✅ 偏离目标解析正确")


def test_apply_deviation():
    """偏离应用：合法目标强制跳转、stay 不推进、非法目标不动状态机"""
    sm = StateMachine()
    sm.force_stage(LearningStage.GUIDED_HINT)

    # 合法目标：回到例题
    applied, desc = apply_deviation(sm, {"target": "reteach_example", "reason": "学生完全卡住"})
    assert applied and sm.current == LearningStage.EXAMPLE and desc == "example"

    # stay：不推进
    sm.force_stage(LearningStage.GUIDED_HINT)
    applied, desc = apply_deviation(sm, {"target": "stay", "reason": "再给一次机会"})
    assert applied and sm.current == LearningStage.GUIDED_HINT and desc == "stay"

    # 无偏离报告：默认推进
    sm.force_stage(LearningStage.GUIDED_HINT)
    applied, desc = apply_deviation(sm, None)
    assert not applied and sm.current == LearningStage.GUIDED_HINT

    # 非法目标：只记录不调整
    applied, desc = apply_deviation(sm, {"target": "乱跳", "reason": "x"})
    assert not applied and desc is None
    print("  ✅ 偏离应用逻辑正确")


def test_build_and_render_context():
    """用真实蓝图组装框架上下文并渲染（供模型每回合拉取）"""
    bp = parse_blueprint(BP_DIR / "calculus.yaml").model_dump()
    room_raw = {
        "id": "t", "domain": "x", "current_stage": 1,
        "current_learning_stage": "guided_hint", "retry_count": 1,
        "node_visits": [1, 1, 0], "bkt_scores": {"极限": 0.87, "导数": 0.55},
    }
    from agora.models import Room
    room = Room(**room_raw)
    sm = StateMachine()
    sm.force_stage(LearningStage.GUIDED_HINT)
    sm.retry_count = 1
    bkt = BKTTracker()
    bkt.update("导数", correct=False)

    ctx = build_framework_context(bp, room, sm, bkt, [{"reason": "此前偏离过"}])
    text = render_framework(ctx)

    assert ctx.learner.node_stage == "导数入门"
    assert ctx.stage_protocol.stage == LearningStage.GUIDED_HINT
    assert "方法论框架" in text
    assert "偏离协议" in text and "report_deviation" in text
    assert "层垒式结构" in text          # knowledge_structure=layered 的指南
    assert "线性推进" in text            # progression_model=linear 的指南
    assert "导数 0." in text             # 已追踪知识点取 BKT 实时值（0.336，非快照 0.55）
    assert "切线 0.00" in text           # 未追踪知识点取房间快照/初始值
    assert "此前偏离 1 次" in text        # 偏离历史
    print("  ✅ 框架上下文组装与渲染正确")


def test_end_to_end_mock():
    """mock 模式端到端：框架上下文注入 + 偏离记录 + history 轨迹"""
    from agora.steward import Steward
    from agora.models import LearningStage as LS

    steward = Steward(blueprints_dir=BP_DIR)
    room = steward.create_room("calculus")
    r = steward.learn_step(room.id, "开始学极限吧")

    # 返回带框架轨迹
    fw = r.get("framework", {})
    assert fw.get("recommended_stage") == "concept"
    assert fw.get("deviations") == []

    # mock fallback 不偏离：状态机正常推进
    assert r["state_machine"]["current"] == "example"

    # history 文件里有框架字段
    history = steward.fs.load_history(room.id)
    assert "framework" in history[-1]
    print("  ✅ mock 端到端：框架轨迹写入 history")


if __name__ == "__main__":
    print("━━━ 方法论框架服务验证 ━━━")
    test_stage_protocols_complete()
    test_domain_guides_cover_all_declarations()
    test_resolve_deviation_target()
    test_apply_deviation()
    test_build_and_render_context()
    test_end_to_end_mock()
    print("\n✅ 全部通过！")
