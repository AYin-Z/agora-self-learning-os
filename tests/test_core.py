"""验证 blueprint 解析 + 状态机 + 完整链路"""
from pathlib import Path
from agora.kernel.blueprint import parse_blueprint, parse_blueprint_str
from agora.kernel.state_machine import StateMachine
from agora.kernel.fs import AgoraFS
from agora.steward import Steward
from agora.models import KnowledgeType

BLUEPRINTS_DIR = Path(__file__).parent.parent / "blueprints"


def test_parse_all_blueprints():
    """验证 5 个模板都能正确解析（含 knowledge_type 标注合法性）"""
    valid = {k.value for k in KnowledgeType}
    for bp_path in sorted(BLUEPRINTS_DIR.glob("*.yaml")):
        bp = parse_blueprint(bp_path)
        assert bp.domain, f"{bp_path.name}: domain 为空"
        assert len(bp.pedagogy_flow) > 0, f"{bp_path.name}: pedagogy_flow 为空"
        for i, node in enumerate(bp.pedagogy_flow):
            assert node.knowledge_type.value in valid, \
                f"{bp_path.name}[{i}] knowledge_type 非法: {node.knowledge_type}"
        types = [n.knowledge_type.value for n in bp.pedagogy_flow]
        print(f"  ✅ {bp_path.name}: {bp.domain} ({len(bp.pedagogy_flow)} 阶段, 类型={types})")


def test_state_machine():
    """验证状态机流转"""
    sm = StateMachine(max_retries=3)

    # 概念 → 例题
    assert sm.current.value == "concept"
    sm.advance()
    assert sm.current.value == "example"

    # 例题 → 你做我评(hint)
    sm.advance()
    assert sm.current.value == "guided_hint"

    # 做错：hint → decompose
    sm.advance(success=False)
    assert sm.current.value == "guided_decompose"
    assert sm.retry_count == 1

    # 再做错：decompose → guided_path
    sm.advance(success=False)
    assert sm.current.value == "guided_path"
    assert sm.retry_count == 2

    # 第三次做错：回退到 example
    sm.advance(success=False)
    assert sm.current.value == "example"
    assert sm.retry_count == 0

    # 从 example → hint，然后做对 → summary
    sm.advance()  # → hint
    sm.advance(success=True)  # → summary
    assert sm.current.value == "summary"

    print("  ✅ 状态机流转正确")


def test_create_room_and_learn():
    """验证创建房间 → 学习交互的完整链路"""
    steward = Steward(blueprints_dir=BLUEPRINTS_DIR)

    # 列出模板
    templates = steward.list_templates()
    assert len(templates) == 5, f"应该有 5 个模板，实际 {len(templates)}"
    print(f"  ✅ 列出 {len(templates)} 个模板")

    # 创建房间
    room = steward.create_room("python")
    assert room.domain == "Python 编程入门"
    print(f"  ✅ 创建房间: {room.id}")

    # 开始学习
    ctx = steward.start_learning(room.id)
    assert ctx["status"] == "active"
    assert ctx["current_node"]["stage"] == "你好，Python！"
    print(f"  ✅ 开始学习: 阶段={ctx['current_node']['stage']}")

    # 学习交互
    result = steward.learn_step(room.id, "print是干什么用的？")
    msgs = result["messages"]
    assert len(msgs) > 0
    assert msgs[0]["role"] == "architect"  # 概念阶段，主教首发
    print(f"  ✅ 学习交互: {len(msgs)} 条消息, 阶段={result['state_machine']['current']}")


def test_invalid_knowledge_type_rejected():
    """knowledge_type 非法值应报错；缺省/合法值应通过"""
    bad = """
domain: "测试"
pedagogy_flow:
  - stage: "节点"
    knowledge_type: "量子纠缠"
"""
    try:
        parse_blueprint_str(bad)
        raise AssertionError("非法 knowledge_type 未报错")
    except ValueError as e:
        assert "knowledge_type" in str(e), str(e)
    # 缺省 → 默认 concept；合法值 → 正常解析
    bp = parse_blueprint_str("""
domain: "测试"
pedagogy_flow:
  - stage: "节点A"
  - stage: "节点B"
    knowledge_type: "memory"
""")
    assert bp.pedagogy_flow[0].knowledge_type == KnowledgeType.CONCEPT
    assert bp.pedagogy_flow[1].knowledge_type == KnowledgeType.MEMORY
    print("  ✅ knowledge_type 校验：非法报错、缺省兜底 concept、合法值可解析")


def test_mastery_assess_mock_path():
    """mock 模式下 CONCEPT 节点引导阶段走 mastery_assess（定性门控全链路）"""
    steward = Steward(blueprints_dir=BLUEPRINTS_DIR)
    room = steward.create_room("python")  # 第一个节点「你好，Python！」= concept
    # 推进到 guided_hint：concept → example → guided_hint
    steward.learn_step(room.id, "开始学吧")
    steward.learn_step(room.id, "Python 是解释型语言，print 把内容输出到屏幕")
    r = steward.learn_step(room.id, "print 把内容显示出来，变量用来存数据，数据类型有整数和字符串")
    # 引导阶段助教应调用 mastery_assess（定性门控），而非 evaluate_answer
    tools = [m.get("tool") for m in r["messages"] if m.get("type") == "tool_call"]
    assert "mastery_assess" in tools, f"CONCEPT 节点应调 mastery_assess，实际调用: {tools}"
    assert "evaluate_answer" not in tools, f"CONCEPT 节点不应调 evaluate_answer，实际调用: {tools}"
    # mastery_assess 返回结构：correctness / quality / feedback
    assess = next(m for m in r["messages"] if m.get("tool") == "mastery_assess")
    result = assess.get("tool_result", {})
    assert "correctness" in result and "quality" in result and "feedback" in result, result
    print(f"  ✅ CONCEPT 节点引导阶段调用 mastery_assess（correctness={result.get('correctness')}, quality={result.get('quality')}）")


if __name__ == "__main__":
    print("━━━ Blueprint 解析 ━━━")
    test_parse_all_blueprints()
    test_invalid_knowledge_type_rejected()
    print("\n━━━ 状态机 ━━━")
    test_state_machine()
    print("\n━━━ 完整链路 ━━━")
    test_create_room_and_learn()
    test_mastery_assess_mock_path()
    print("\n✅ 全部通过！")
