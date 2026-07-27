"""证伪实验：验证同一套推进机制读不同蓝图，走出不同学习节奏。

不依赖 LLM，纯用 next_node_index 策略函数 + 模拟掌握度演化。
目的：证明 progression_model 字段真的改变了系统行为（路线 B 成立）。
"""
from pathlib import Path
from agora.kernel.blueprint import parse_blueprint
from agora.kernel.state_machine import next_node_index
from agora.models import ProgressionModel

BP_DIR = Path(__file__).resolve().parent.parent / "blueprints"


def simulate(bp_path: Path, learn_rate: float = 0.35, max_steps: int = 30):
    """模拟一个学生走完一门课，返回访问序列。

    learn_rate: 每次访问一个节点，其掌握度提升的量（模拟真实学习增量）。
    """
    bp = parse_blueprint(bp_path)
    n = len(bp.pedagogy_flow)
    prog = bp.progression_model
    names = [node.stage for node in bp.pedagogy_flow]

    visits = [0] * n
    mastery = [0.0] * n
    sequence = []          # 访问顺序（节点名）
    idx = 0                # 从第一个节点开始

    for step in range(max_steps):
        # 学习当前节点：访问计数 +1，掌握度提升（含遗忘衰减模拟）
        visits[idx] += 1
        mastery[idx] = min(1.0, mastery[idx] + learn_rate)
        # 其他节点轻微遗忘（只对 interleaved 有意义，linear 走过不回头）
        for j in range(n):
            if j != idx:
                mastery[j] = max(0.0, mastery[j] - 0.03)
        sequence.append(names[idx])

        nxt, done = next_node_index(prog, idx, n, visits, mastery)
        if done:
            break
        idx = nxt

    return bp, names, sequence, visits, mastery


def report(bp_path: Path):
    bp, names, seq, visits, mastery = simulate(bp_path)
    print(f"\n{'='*60}")
    print(f"领域: {bp.domain}")
    print(f"  knowledge_structure = {bp.knowledge_structure.value}")
    print(f"  progression_model   = {bp.progression_model.value}")
    print(f"  节点: {names}")
    print(f"{'-'*60}")
    print(f"  学习路径 ({len(seq)} 步):")
    print(f"    {' → '.join(seq)}")
    print(f"  各节点访问次数: {dict(zip(names, visits))}")
    print(f"  最终掌握度: {dict(zip(names, [round(m,2) for m in mastery]))}")
    return bp, seq, visits


if __name__ == "__main__":
    print("\n" + "#"*60)
    print("# 证伪实验：progression_model 是否真的改变系统行为？")
    print("#"*60)

    _, cseq, cvisits = report(BP_DIR / "calculus.yaml")
    _, eseq, evisits = report(BP_DIR / "english.yaml")

    print(f"\n{'='*60}")
    print("判定：")
    linear_no_repeat = all(v == 1 for v in cvisits)
    inter_has_repeat = any(v > 1 for v in evisits)
    linear_ordered = cseq == sorted(set(cseq), key=cseq.index) and len(cseq) == len(set(cseq))
    inter_rotates = len(eseq) > len(set(eseq))

    print(f"  [微积分/linear]  每节点只学1次、顺序不回头: "
          f"{'✅' if linear_no_repeat and linear_ordered else '❌'}")
    print(f"  [英语/interleaved] 节点被复现(>1次)、轮转交替: "
          f"{'✅' if inter_has_repeat and inter_rotates else '❌'}")

    verdict = linear_no_repeat and linear_ordered and inter_has_repeat and inter_rotates
    print(f"\n  结论: {'✅ 路线B成立——同一机制读不同蓝图走出不同节奏' if verdict else '❌ 行为无差异，抽象未生效'}")
    print(f"{'='*60}\n")
