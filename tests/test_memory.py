"""三层记忆子系统测试（DeepTutor 风格 L1/L2/L3）

用真实 Steward mock 跑 9 回合真实交互（创建房间 → learn_step 若干次，
用户发言含「太难了」「不懂」等情绪词；极限概念节点用 mastery_assess 判分答错、
导数入门节点用 evaluate_answer 答错多次制造低掌握度），验证：

1. ensure_layout 创建 memory/L1、L2、L3 目录结构
2. consolidate_node("极限概念") 生成 L2 文件：含节点名、L1 引用、事实条目非空
3. 确定性：重复 consolidate 同输入同输出（幂等）
4. 偏离记录：注入带 report_deviation 的 L1 事件后，L2 含偏离事实
5. synthesize_profile 生成 profile.md：薄弱环节指向正确节点、有 L2 溯源
6. read_l2 / read_profile 可解析回 dict

跑法（测试会写 ~/.agora，故用临时 HOME）：
    mkdir -p .tmp-home-s3
    HOME=$(pwd)/.tmp-home-s3 PYTHONPATH=. python tests/test_memory.py
"""
import json
import os
import shutil
import time
from pathlib import Path

# ── 必须在导入 agora 之前设置临时 HOME（AgoraFS.DEFAULT_AGORA_DIR 在导入时求值）──
_TMP_HOME = Path(__file__).resolve().parent.parent / ".tmp-home-s3"
_TMP_HOME.mkdir(parents=True, exist_ok=True)
os.environ["HOME"] = str(_TMP_HOME)
os.environ["AGORA_LLM_PROVIDER"] = "mock"

from agora.kernel.fs import AgoraFS          # noqa: E402
from agora.kernel.memory import MemoryStore  # noqa: E402
from agora.steward import Steward            # noqa: E402

BLUEPRINTS_DIR = Path(__file__).resolve().parent.parent / "blueprints"

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = ""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  ❌ {name}" + (f" — {detail}" if detail else ""))


def main():
    # 清理上次残留，保证确定性起点
    if (_TMP_HOME / ".agora").exists():
        shutil.rmtree(_TMP_HOME / ".agora")

    fs = AgoraFS(root=_TMP_HOME / ".agora")
    steward = Steward(fs=fs, blueprints_dir=BLUEPRINTS_DIR, llm_provider="mock")

    # ── 真实交互：创建微积分房间，跑 9 回合 ──
    room = steward.create_room("calculus")
    room_id = room.id
    print(f"\n房间 {room_id}，蓝图微积分（极限概念→导数入门→积分思想）")

    steward.start_learning(room_id)
    # 注意 append_history 文件名是 int(time.time())（1 秒分辨率），
    # 回合间 sleep 保证文件名不冲突、L1 引用稳定
    turns = [
        # (发言, 期望该回合开始时的节点)
        ("极限是什么？感觉太难了", "极限概念"),     # concept
        ("再举一个例子吧，我还是不懂", "极限概念"),   # example
        ("极限就是当 x 趋近 a 时函数值趋近 L", "极限概念"),  # guided_hint：mastery_assess 命中关键词 → 成功 → 导数入门
        ("导数怎么算？", "导数入门"),            # concept
        ("再讲一个例题吧", "导数入门"),          # example
        ("太难了，我不会算", "导数入门"),         # guided_hint：evaluate_answer 判 0.0 → retry1 → guided_decompose
        ("完全不懂，能给个思路吗", "导数入门"),     # guided_decompose：判 0.0 → retry2 → guided_path
        ("导数就是变化率", "导数入门"),          # guided_path：判 0.667（成功）→ SUMMARY → 积分思想
        ("积分是面积的累积吗？", "积分思想"),      # concept
    ]
    for i, (msg, expected_node) in enumerate(turns, start=1):
        result = steward.learn_step(room_id, msg)
        # learn_step 返回结构里 current_node 是回合开始时的节点
        assert "messages" in result, f"第 {i} 回合返回异常: {result}"
        assert result["current_node"]["stage"] == expected_node, (
            f"第 {i} 回合应处于「{expected_node}」，实际「{result['current_node']['stage']}」"
        )
        time.sleep(1.05)  # 规避 history 文件名同秒覆盖

    print("\n── 1. ensure_layout 目录结构 ──")
    store = MemoryStore(fs, room_id)
    layout = store.ensure_layout()
    check("memory/L1 已创建", (Path(layout["l1"])).is_dir())
    check("memory/L2 已创建", (Path(layout["l2"])).is_dir())
    check("memory/L3 已创建", (Path(layout["l3"])).is_dir())
    check("L1 指针目录含 README", (Path(layout["l1"]) / "README.md").exists())

    l1 = store.read_l1()
    check("read_l1 全量读取（≥9 条）", len(l1) >= 9, f"实际 {len(l1)} 条")
    check("read_l1 每条带 _l1_file 引用", all(e.get("_l1_file") for e in l1))

    print("\n── 2. consolidate_node：L2 节点摘要 ──")
    c1 = store.consolidate_node("极限概念")
    check("返回 dict 含节点名", c1["node"] == "极限概念")
    check("回合数 ≥ 3", c1["turns"] >= 3, f"实际 {c1['turns']}")
    check("事实条目非空（发言+判分）", len(c1["facts"]) >= 3, f"实际 {len(c1['facts'])} 条")
    check("判分记录含 mastery_assess 成功判分", c1["evaluations"] and c1["evaluations"][0] >= 0.6,
          f"判分 {c1['evaluations']}")
    check("情绪信号统计非空", len(c1["emotion_counts"]) > 0,
          f"{c1['emotion_counts']}")

    l2_path = store.l2_dir / "node_极限概念.md"
    l2_text = l2_path.read_text(encoding="utf-8")
    check("L2 文件已生成", l2_path.exists())
    check("L2 内容含节点名标题", "# 极限概念" in l2_text)
    check("L2 内容引用 L1 文件名", "[L1:" in l2_text)
    check("L2 内容含事实条目", "- [L1:" in l2_text)
    check("L2 含判分事实与情绪信号", "判分" in l2_text and "情绪信号" in l2_text)
    check("L2 平均判分 ≥ 0.6（概念节点答对已掌握）",
          (c1["avg_correctness"] if c1["avg_correctness"] is not None else 0.0) >= 0.6,
          f"avg={c1['avg_correctness']}")

    print("\n── 3. 确定性：重复 consolidate 同输入同输出 ──")
    c2 = store.consolidate_node("极限概念")
    check("两次 consolidate 输出一致", c1 == c2)
    check("L2 文件幂等不报错", l2_path.exists())

    print("\n── 4. 偏离记录溯源（注入带 report_deviation 的 L1 事件）──")
    # 直接注入一条带 framework.deviations 的历史记录（模拟模型报告偏离）
    fs.append_history(room_id, {
        "user": "我还是不懂，讲过的又忘了",
        "responses": [{"role": "coach", "content": "我们回到概念再讲一遍", "type": "speak"}],
        "stage": "guided_hint",
        "framework": {
            "learner": {"node_stage": "极限概念", "learning_stage": "guided_hint"},
            "deviations": [{"agent": "coach", "reason": "学习者概念未建立，需要回到概念讲解", "target": "reteach_concept", "ack": True}],
        },
        "timestamp": "2026-08-01T10:00:00.000000",
    })
    c3 = store.consolidate_node("极限概念")
    dev_facts = [f for f in c3["facts"] if "偏离报告" in f]
    check("L2 含偏离事实条目", len(dev_facts) == 1, f"实际 {len(dev_facts)} 条")
    check("偏离事实含 reason 与 target", dev_facts and "reteach_concept" in dev_facts[0])
    check("偏离摘要含 reason 原文", any(
        d.get("reason") == "学习者概念未建立，需要回到概念讲解"
        for d in c3["deviations"]
    ))
    l2_text2 = l2_path.read_text(encoding="utf-8")
    check("L2 文件含偏离记录", "偏离" in l2_text2)

    # 其余节点摘要（导数入门有多条 evaluate_answer 判分；积分思想无判分）
    c_node2 = store.consolidate_node("导数入门")
    check("导数入门 L2：5 回合、3 次判分（答错两次+成功一次）",
          c_node2["turns"] == 5 and c_node2["evaluations"] == [0.0, 0.0, 0.667],
          f"turns={c_node2['turns']} evals={c_node2['evaluations']}")
    c_node3 = store.consolidate_node("积分思想")
    check("积分思想 L2 生成（1 回合，无判分）",
          c_node3["turns"] == 1 and c_node3["evaluations"] == [])

    print("\n── 5. synthesize_profile：L3 学习者画像 ──")
    p1 = store.synthesize_profile()
    profile_path = store.l3_dir / "profile.md"
    profile_text = profile_path.read_text(encoding="utf-8") if profile_path.exists() else ""
    check("profile.md 已生成", profile_path.exists())
    check("画像非空（薄弱/偏好/节奏/高光齐全）",
          p1["weakness"] and p1["preferences"] and p1["pace"] and p1["highlights"])
    check("薄弱环节指向正确节点（导数入门平均判分 0.22 最低）",
          p1["weakness"][0]["node"] == "导数入门",
          f"实际 {[w['node'] for w in p1['weakness']]}")
    check("薄弱环节带 L2 溯源", "(L2: 导数入门)" in str(p1["weakness"][0]))
    check("profile.md 含四大小节", all(s in profile_text for s in
          ["## 学习偏好", "## 薄弱环节", "## 学习节奏", "## 高光时刻"]))
    check("profile.md 条目带 (L2: 溯源)", "(L2:" in profile_text)
    check("高光时刻包含成功判分回合（导数入门 0.667）",
          any(h["node"] == "导数入门" and h["correctness"] == 0.667 for h in p1["highlights"]))
    check("画像数据截至时间来自 L1（确定性）", p1["as_of"] is not None)

    print("\n── 6. read_l2 / read_profile 解析回 dict ──")
    l2_docs = store.read_l2()
    check("read_l2 返回 3 个节点摘要", len(l2_docs) == 3, f"实际 {len(l2_docs)} 个")
    node1_doc = next((d for d in l2_docs if d["node"] == "极限概念"), None)
    check("read_l2 可解析节点名/回合数/事实",
          node1_doc and node1_doc["turns"] >= 3 and len(node1_doc["facts"]) > 0)
    check("read_l2 摘要与写入一致（含偏离事实）",
          node1_doc and any("偏离报告" in f for f in node1_doc["facts"]))
    prof = store.read_profile()
    check("read_profile 可解析回 dict", prof is not None and prof["room_id"] == room_id)
    check("read_profile 含四大小节字段",
          all(k in prof for k in ["preferences", "weakness", "pace", "highlights"]))

    # ── 汇总示例 ──
    print(f"\nL2 摘要示例（前 12 行）：\n" + "\n".join(l2_text.splitlines()[:12]))
    print(f"\nL3 画像示例（前 16 行）：\n" + "\n".join(profile_text.splitlines()[:16]))

    print(f"\n结果：通过 {PASS} 项，失败 {FAIL} 项")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        # 跑完清理临时 HOME（测试产物可删）
        shutil.rmtree(_TMP_HOME, ignore_errors=True)
