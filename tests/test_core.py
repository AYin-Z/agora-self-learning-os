"""验证 blueprint 解析 + 状态机 + 完整链路"""
from pathlib import Path
from agora.kernel.blueprint import parse_blueprint
from agora.kernel.state_machine import StateMachine
from agora.kernel.fs import AgoraFS
from agora.steward import Steward

BLUEPRINTS_DIR = Path("/home/ayin/Current_Works/self-learning-os/blueprints")


def test_parse_all_blueprints():
    """验证 5 个模板都能正确解析"""
    for bp_path in sorted(BLUEPRINTS_DIR.glob("*.yaml")):
        bp = parse_blueprint(bp_path)
        assert bp.domain, f"{bp_path.name}: domain 为空"
        assert len(bp.pedagogy_flow) > 0, f"{bp_path.name}: pedagogy_flow 为空"
        print(f"  ✅ {bp_path.name}: {bp.domain} ({len(bp.pedagogy_flow)} 阶段)")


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


if __name__ == "__main__":
    print("━━━ Blueprint 解析 ━━━")
    test_parse_all_blueprints()
    print("\n━━━ 状态机 ━━━")
    test_state_machine()
    print("\n━━━ 完整链路 ━━━")
    test_create_room_and_learn()
    print("\n✅ 全部通过！")
