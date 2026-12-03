"""间隔复习调度器验证（agora/kernel/scheduler.py）

覆盖：间隔序列完整性 / next_interval_days / is_due 边界 / 知识类型默认值。

跑法：PYTHONPATH=. python tests/test_scheduler.py
"""
from agora.kernel.scheduler import (
    SpacedRepetitionScheduler, INTERVAL_SEQUENCES,
)
from agora.models import KnowledgeType, BlueprintNode


def test_interval_sequences_complete():
    """4 种知识类型都有间隔序列，且为非空非负整数列表"""
    assert set(INTERVAL_SEQUENCES.keys()) == set(KnowledgeType)
    for kt in KnowledgeType:
        seq = INTERVAL_SEQUENCES.get(kt)
        assert seq is not None, f"{kt} 缺间隔序列"
        assert isinstance(seq, list) and len(seq) > 0, f"{kt} 间隔序列不能为空"
        assert all(isinstance(d, int) and d >= 0 for d in seq), f"{kt} 间隔须为非负整数"
    print("  ✅ 4 种知识类型间隔序列完整（MEMORY/CONCEPT/PROCEDURE/DESIGN）")


def test_next_interval_days():
    """next_interval_days：按知识类型取间隔，visits=0 立即到期，超长停留末间隔"""
    s = SpacedRepetitionScheduler()
    # MEMORY: [0,1,3,7,14,30,60] —— 第 k 次复习后取第 k-1 个间隔
    assert s.next_interval_days(0, "memory") == 0    # 从未复习：立即到期
    assert s.next_interval_days(1, "memory") == 0    # 首次复习后当天复现（浸泡式高频）
    assert s.next_interval_days(2, "memory") == 1
    assert s.next_interval_days(3, "memory") == 3
    assert s.next_interval_days(4, "memory") == 7
    assert s.next_interval_days(7, "memory") == 60
    # 超过序列长度：停留在最后一个间隔
    assert s.next_interval_days(9, "memory") == 60
    # CONCEPT: [3,7,14,30]
    assert s.next_interval_days(0, "concept") == 0   # 从未复习：立即到期
    assert s.next_interval_days(1, "concept") == 3
    assert s.next_interval_days(2, "concept") == 7
    assert s.next_interval_days(5, "concept") == 30
    # PROCEDURE: [3,7,14]
    assert s.next_interval_days(1, "procedure") == 3
    # DESIGN: [14,28]
    assert s.next_interval_days(1, "design") == 14
    print("  ✅ next_interval_days 按知识类型取间隔、边界正确")


def test_is_due_boundaries():
    """is_due 边界：首次立即到期 / 间隔内不到期 / 超过间隔到期"""
    s = SpacedRepetitionScheduler()
    # ① 首次立即到期：从未复习（visits=0）任何时候都到期
    assert s.is_due(0, 0, KnowledgeType.MEMORY) is True
    assert s.is_due(0, 99, KnowledgeType.CONCEPT) is True
    # ② 间隔内不到期：距上次复习未达下一间隔
    assert s.is_due(1, 2, "concept") is False     # concept 首次复习后第 3 天才到期
    assert s.is_due(2, 0, "memory") is False      # memory 第 2 次复习后间隔 1 天
    assert s.is_due(1, 1, "procedure") is False   # procedure 首次复习后间隔 3 天
    assert s.is_due(1, 13, "design") is False     # design 首次复习后间隔 14 天
    # ③ 超过间隔到期：达到/超过下一间隔
    assert s.is_due(1, 3, "concept") is True      # 恰达 3 天 → 到期
    assert s.is_due(1, 4, "concept") is True
    assert s.is_due(2, 1, "memory") is True
    assert s.is_due(1, 14, "design") is True
    print("  ✅ is_due 边界：首次立即到期 / 间隔内不到期 / 超过间隔到期")


def test_knowledge_type_default():
    """未知/缺失知识类型 → 按 CONCEPT 兜底；BlueprintNode 默认 CONCEPT"""
    s = SpacedRepetitionScheduler()
    # 缺失（None）
    assert s.next_interval_days(1, None) == 3
    assert s.is_due(1, 2, None) is False
    assert s.is_due(1, 3, None) is True
    # 未知字符串
    assert s.next_interval_days(1, "不存在的类型") == 3
    assert s.is_due(1, 3, "unknown") is True
    # 蓝图节点默认值：旧蓝图零改动兼容（默认 concept）
    assert BlueprintNode(stage="旧节点").knowledge_type == KnowledgeType.CONCEPT
    # 显式标注可被解析
    assert BlueprintNode(stage="新节点", knowledge_type="memory").knowledge_type == KnowledgeType.MEMORY
    print("  ✅ 未知知识类型与蓝图节点默认值兜底为 CONCEPT")


def test_next_node_index_spaced_interleaved():
    """next_node_index 的 INTERLEAVED 分支：间隔复习感知（到期优先/最接近到期兜底/无参兼容）"""
    from agora.kernel.state_machine import next_node_index
    from agora.models import ProgressionModel
    visits = [2, 2, 2]
    kts = ["memory", "memory", "memory"]  # memory 第 2 次复习后间隔 1 天

    # ① 到期节点里选掌握度最低的：days=[1,0,5] → 节点0/2 到期(1天)，节点1 未到期(0<1)
    nxt, done = next_node_index(
        ProgressionModel.INTERLEAVED, 0, 3, visits, [0.6, 0.8, 0.7],
        days_since_last=[1, 0, 5], knowledge_types=kts,
    )
    assert (nxt, done) == (0, False)  # 到期 {0,2} 中掌握度最低 0.6 → 节点0

    # ② 全部未到期 → 选最接近到期的（剩余天数最少，并列按掌握度低/访问少兜底）
    nxt, _ = next_node_index(
        ProgressionModel.INTERLEAVED, 0, 3, visits, [0.8, 0.6, 0.7],
        days_since_last=[0, 0, 0], knowledge_types=kts,
    )
    assert nxt == 1  # 全部剩 1 天并列 → 掌握度最低 0.6 → 节点1

    # ③ 知识类型差异：CONCEPT 首次复习后间隔 3 天，days=1 未到期 → 只能选它（最接近到期）
    nxt, _ = next_node_index(
        ProgressionModel.INTERLEAVED, 0, 3, [1, 1, 1], [0.9, 0.9, 0.5],
        days_since_last=[1, 0, 8], knowledge_types=["concept", "procedure", "design"],
    )
    assert nxt == 0  # concept 间隔 3 天剩 2 天最接近到期；design 间隔 14 天剩 6 天

    # ④ 无时间参数 → 退回旧逻辑（掌握度最低优先），向后兼容
    nxt, _ = next_node_index(ProgressionModel.INTERLEAVED, 0, 3, visits, [0.6, 0.8, 0.7])
    assert nxt == 0  # 旧逻辑：掌握度最低 0.6 → 节点0
    print("  ✅ next_node_index INTERLEAVED 间隔复习感知正确、无参时退回旧逻辑")


if __name__ == "__main__":
    print("━━━ 间隔复习调度器验证 ━━━")
    test_interval_sequences_complete()
    test_next_interval_days()
    test_is_due_boundaries()
    test_knowledge_type_default()
    test_next_node_index_spaced_interleaved()
    print("\n✅ 全部通过！")
