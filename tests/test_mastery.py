"""近因加权掌握度策略（agora/kernel/mastery.py）验证

覆盖：
1. compute_mastery 单元测试：空历史 / 置信上限 / 近因加权 / 归一
2. RecencyMasteryTracker 行为测试：接口对齐 BKTTracker
3. 端到端：Test Harness 双策略预测对比（BKT vs 近因加权）

跑法：
    HOME=<本仓库>/.tmp-home-s2 PYTHONPATH=. python tests/test_mastery.py
（测试会写 ~/.agora 的房间，已隔离到临时 HOME，跑完可删 .tmp-home-s2）
"""
import itertools
import os
from pathlib import Path

# ── 隔离 HOME：避免污染真实 ~/.agora（须在 import agora 之前设置）──
TMP_HOME = Path(__file__).parent.parent / ".tmp-home-s2"
TMP_HOME.mkdir(parents=True, exist_ok=True)
os.environ["HOME"] = str(TMP_HOME)

from agora.kernel.mastery import (
    compute_mastery,
    RecencyMasteryTracker,
    RECENCY_WEIGHTS,
    CONFIDENCE_CAP,
    MASTERY_THRESHOLD,
)

BP_DIR = Path(__file__).parent.parent / "blueprints"


# ── 1. compute_mastery 单元测试 ──


def test_compute_mastery_empty_history():
    """空历史 → 0.0"""
    assert compute_mastery([]) == 0.0
    print(f"  ✅ 空历史 → 0.0")


def test_compute_mastery_confidence_cap():
    """置信上限：1 次全对最多 0.5，2 次全对最多 0.8（"运气不能掌握"）"""
    assert CONFIDENCE_CAP.get(1) == 0.5
    assert CONFIDENCE_CAP.get(2) == 0.8

    # 全对 1 次 → 0.5（若不加封顶，加权正确率会是 1.0）
    assert compute_mastery([True]) == 0.5
    # 全对 2 次 → 0.8
    assert compute_mastery([True, True]) == 0.8
    # 全对 5 次 → 1.0（证据充足，不再封顶）
    assert compute_mastery([True] * 5) == 1.0
    # 全错同样受封顶逻辑约束（但本身为 0，封顶不改变结果）
    assert compute_mastery([False]) == 0.0
    assert compute_mastery([False, False]) == 0.0
    print(f"  ✅ 置信上限：1 次→{compute_mastery([True])}，2 次→{compute_mastery([True, True])}，5 次→{compute_mastery([True]*5)}")


def test_compute_mastery_recency_weighting():
    """近因加权：同样 3 对 2 错，先错后对（新近正确）分数高于先对后错"""
    late_correct = compute_mastery([False, False, True, True, True])   # 先错后对
    early_correct = compute_mastery([True, True, True, False, False])  # 先对后错
    assert late_correct > early_correct, f"{late_correct} 应 > {early_correct}"

    # 具体数值（手工核算）：权重 (0.5, 0.7, 0.85, 0.95, 1.0)
    # 先错后对 = (0.85+0.95+1.0)/4.0 = 0.7；先对后错 = (0.5+0.7+0.85)/4.0 = 0.5125
    assert late_correct == 0.7, late_correct
    assert abs(early_correct - 0.5125) < 1e-9, early_correct
    print(f"  ✅ 近因加权：先错后对 {late_correct} > 先对后错 {early_correct}")


def test_compute_mastery_normalized_unit_interval():
    """加权归一：分数 ∈ [0,1]（compute_mastery 内部按权重和归一）

    显式验证：把 RECENCY_WEIGHTS 归一化到和为 1，权重和 == 1，
    再对所有长度 ≤ 5 的对错序列穷举，分数都落在 [0,1]。
    """
    wsum = sum(RECENCY_WEIGHTS)
    norm_weights = [w / wsum for w in RECENCY_WEIGHTS]
    assert abs(sum(norm_weights) - 1.0) < 1e-9

    for n in range(1, 6):
        for combo in itertools.product([False, True], repeat=n):
            s = compute_mastery(list(combo))
            assert 0.0 <= s <= 1.0, f"history={combo} → {s} 越界"
    # 5 次全错 → 0.0（下界）
    assert compute_mastery([False] * 5) == 0.0
    print(f"  ✅ 加权归一：{2 ** 1 + 2 ** 2 + 2 ** 3 + 2 ** 4 + 2 ** 5} 种历史全在 [0,1] 内")


# ── 2. RecencyMasteryTracker 行为测试 ──


def test_recency_tracker_basic():
    """Tracker 接口对齐 BKTTracker：update / mastery_level / is_mastered / overall_mastery / summary"""
    t = RecencyMasteryTracker()

    # 未追踪的知识点 → 0.0
    assert t.mastery_level("极限") == 0.0
    assert t.summary()["total_points"] == 0
    assert t.overall_mastery() == 0.0

    # 1 次全对 → 0.5（封顶）；2 次 → 0.8；3 次 → 1.0（达到掌握阈值 0.85）
    t.update("极限", True)
    assert t.mastery_level("极限") == 0.5
    assert not t.is_mastered("极限")
    t.update("极限", True)
    assert t.mastery_level("极限") == 0.8
    assert not t.is_mastered("极限")
    t.update("极限", True)
    assert t.mastery_level("极限") == 1.0
    assert t.is_mastered("极限")

    # 第二个知识点答错
    t.update("导数", False)
    assert t.mastery_level("导数") == 0.0
    assert abs(t.overall_mastery() - 0.5) < 1e-9  # (1.0 + 0.0) / 2
    s = t.summary()
    assert s["total_points"] == 2 and s["mastered"] == 1
    assert s["points"]["极限"]["history_len"] == 3
    assert s["points"]["导数"]["mastery"] == 0.0

    # 接口对齐 BKTTracker（应有同名方法）
    for api in ("update", "batch_update", "mastery_level", "is_mastered", "overall_mastery", "summary"):
        assert hasattr(t, api), f"缺少接口 {api}"
    print("  ✅ Tracker 行为正确：封顶/掌握/汇总/接口对齐均通过")


# ── 3. 端到端：Test Harness 双策略预测对比 ──


def test_end_to_end_harness_comparison():
    """跑一个真实场景（微积分 × Struggling，≤10 轮）：验证 metrics 字段被填充、无异常，
    并打印 BKT vs 近因加权两策略的预测准确率对比。"""
    from agora.steward import Steward
    from agora.testing.runner import ScenarioRunner
    from agora.testing.metrics import Scenario

    steward = Steward(blueprints_dir=BP_DIR)
    runner = ScenarioRunner(steward, verbose=False)
    scenario = Scenario(
        "mastery-calculus-struggling",
        "掌握度策略对比 · 微积分 × Struggling",
        "calculus", "struggling",
        description="近因加权策略 vs BKT 的预测准确率对比",
        max_turns=10,
    )
    m = runner.run_scenario(scenario)

    # ── metrics 字段被填充 ──
    assert m.total_turns > 0, "场景应产生至少一轮交互"
    # 每轮 recency_mastery 都是 [0,1] 的合法值
    for t in m.turn_details:
        assert 0.0 <= t.recency_mastery <= 1.0, f"turn {t.turn_index} recency_mastery={t.recency_mastery}"
    # 双策略准确率均为合法比例
    assert 0.0 <= m.bkt_prediction_accuracy <= 1.0
    assert 0.0 <= m.recency_prediction_accuracy <= 1.0
    assert m.better_strategy in ("", "bkt", "recency", "tie")
    # 样本 ≥ 5 时必须给出裁决；样本不足则不做裁决
    if m.prediction_samples >= 5:
        assert m.better_strategy != "", "样本充足时必须裁决"
    else:
        assert m.better_strategy == ""

    # ── 打印两策略预测准确率对比 ──
    print(f"  ✅ 端到端跑通：{m.total_turns} 轮，{m.prediction_samples} 个 guided 判分样本计入对比")
    verdict = m.better_strategy or "样本不足(<5)，不作裁决"
    print(f"  📊 BKT 预测准确率: {m.bkt_prediction_accuracy:.0%}  |  "
          f"近因加权预测准确率: {m.recency_prediction_accuracy:.0%}  |  胜者: {verdict}")
    print(m.summary())


if __name__ == "__main__":
    print("━━━ 近因加权掌握度（mastery.py）验证 ━━━")
    print("── 1. compute_mastery 单元测试 ──")
    test_compute_mastery_empty_history()
    test_compute_mastery_confidence_cap()
    test_compute_mastery_recency_weighting()
    test_compute_mastery_normalized_unit_interval()
    print("\n── 2. RecencyMasteryTracker 行为测试 ──")
    test_recency_tracker_basic()
    print("\n── 3. 端到端：Harness 双策略预测对比 ──")
    test_end_to_end_harness_comparison()
    print("\n✅ 全部通过！")
