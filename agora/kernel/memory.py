"""三层记忆子系统（借鉴 DeepTutor 的 memory 设计）

Agora 目前所有状态在 ~/.agora/rooms/{room_id}/：room.json + blueprint.yaml +
history/{ts}.json（每回合一条交互记录），但 history 从未被消费 —— 重启后模型
不认识学习者。本模块把 history 升级为「文件式、可读可审计」的三层记忆：

- **L1 事件流**：追加式、只读事实 —— 直接复用 history/（每回合一条记录），
  L2 文档内引用 history 文件名（时间戳）即可溯源，不复制数据。
- **L2 事实摘要**：按 surface（教学节点，如「极限概念」）组织的摘要文档，
  每条事实条目引用 L1 文件名，可溯源。存放于 memory/L2/node_{节点}.md。
- **L3 综合画像**：跨 L2 的综合（学习偏好 / 薄弱环节 / 学习节奏 / 高光时刻），
  每条附 (L2: {节点}) 溯源。存放于 memory/L3/profile.md。

核心原则（DeepTutor）：文件式、可读可审计、刻意不用隐藏向量库 ——
「档案中没有任何不可追溯的内容」。

设计约束：
- 纯同步、无第三方依赖、确定性（同输入同输出，可测试）。
- mock/确定性模式：consolidate_node / synthesize_profile 用规则统计实现；
  LLM 预留接口（consolidate_node_llm / synthesize_profile_llm）只留骨架，
  将来可用 agora.agents.llm 的 create_llm 实现，不在此处真正调用 LLM。

文件布局（MemoryStore 负责维护）：
    {room_dir}/memory/
    ├── L1/                  # 指针目录（占位；实际 L1 事件流直接复用 history/）
    ├── L2/
    │   └── node_极限概念.md  # 节点摘要（元信息 + 事实条目 + 结构化 JSON 块）
    └── L3/
        └── profile.md       # 学习者综合画像
"""

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Optional

from agora.kernel.fs import AgoraFS

# ── 确定性规则使用的常量 ──

# 情绪信号词（与 agora/agents/tools.py 的 frustration_signals 对齐并扩充；
# 用短语而非单字，避免「累」误命中「累积」这类普通词）
EMOTION_SIGNALS = ["不会", "不懂", "太难", "太复杂", "烦", "好累", "累了", "累死", "放弃", "崩溃", "不知道"]

# 判分成功阈值（与 Steward.learn_step 一致：correctness >= 0.6 视为 success）
SUCCESS_THRESHOLD = 0.6

# 判分工具白名单：定量门控 evaluate_answer（MEMORY/PROCEDURE 节点）与
# 定性门控 mastery_assess（CONCEPT/DESIGN 节点，Feynman 式）都返回 correctness。
# 规格要求提取 evaluate_answer 的判分；这里同时吸收 mastery_assess ——
# 否则 concept 类节点（如「极限概念」）的判分会被漏掉，薄弱环节判定失真。
JUDGE_TOOLS = ("evaluate_answer", "mastery_assess")

# 事实条目中用户发言的最大展示长度（超过截断，完整文本保留在结构化数据里）
FACT_MSG_MAXLEN = 40

# 无 LLM 时 L2/L3 文档的「生成方式」标注
GENERATION_MODE = "确定性规则摘要（无 LLM，同输入同输出）"

# 情绪信号词分组（供 L3 学习偏好推断）
STYLE_PREFERENCE_RULES = [
    ("主动提问", ["为什么", "怎么", "如何", "是什么", "啥是", "？", "?"]),
    ("偏好示例", ["例子", "举例", "比如", "示范", "例 子"]),
    ("寻求确认", ["对不对", "对吗", "是吧", "是吗", "对吗"]),
    ("情绪表达", EMOTION_SIGNALS),
]


def _truncate(text: str, maxlen: int = FACT_MSG_MAXLEN) -> str:
    """截断长文本用于展示（保留完整内容于结构化数据）。"""
    text = (text or "").replace("\n", " ").strip()
    return text if len(text) <= maxlen else text[:maxlen] + "…"


def _sanitize_filename(name: str) -> str:
    """把节点名清洗为安全的文件名（保留中文，替换路径分隔符等）。"""
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("._")
    return cleaned or "unnamed"


class MemoryStore:
    """房间三层记忆的读写入口。

    Args:
        fs: AgoraFS 实例（已有）；memory 根目录从 fs.memory_dir(room_id) 派生。
        room_id: 房间 ID。
    """

    L1_DIR = "L1"
    L2_DIR = "L2"
    L3_DIR = "L3"

    def __init__(self, fs: AgoraFS, room_id: str):
        self.fs = fs
        self.room_id = room_id
        self.root: Path = fs.memory_dir(room_id)
        self.l1_dir = self.root / self.L1_DIR
        self.l2_dir = self.root / self.L2_DIR
        self.l3_dir = self.root / self.L3_DIR

    # ── 目录布局 ──

    def ensure_layout(self) -> dict:
        """创建 memory/L1、memory/L2、memory/L3 目录结构。

        Returns:
            三个目录的路径 dict（{"l1": ..., "l2": ..., "l3": ..., "root": ...}）。
        """
        for d in (self.l1_dir, self.l2_dir, self.l3_dir):
            d.mkdir(parents=True, exist_ok=True)
        # L1 占位说明：事件流直接复用 history/，L1 目录仅作指针/占位
        if not (self.l1_dir / "README.md").exists():
            (self.l1_dir / "README.md").write_text(
                "# L1 事件流（指针目录）\n\n"
                "本层不复制数据：L1 事件流即房间的 history/{timestamp}.json，\n"
                "追加式、只读。L2 摘要文档通过文件名引用 L1 时间戳溯源。\n",
                encoding="utf-8",
            )
        return {
            "root": str(self.root),
            "l1": str(self.l1_dir),
            "l2": str(self.l2_dir),
            "l3": str(self.l3_dir),
        }

    # ── L1 事件流 ──

    def read_l1(self) -> list[dict]:
        """读取 L1 事件流（全量 history，按时间升序）。

        复用 fs.load_history 获取全部条目，并给每条附上 `_l1_file`
        （history 文件名，即 L1 引用用的时间戳），供 L2 溯源。
        """
        entries = self.fs.load_history(self.room_id, limit=10**9)
        # load_history 会跳过解析失败的文件；为对齐文件名，此处同样跳过失败项
        hist_dir = self.fs.room_dir(self.room_id) / "history"
        parsed_names: list[str] = []
        if hist_dir.exists():
            for f in sorted(hist_dir.glob("*.json")):
                try:
                    json.loads(f.read_text(encoding="utf-8"))
                    parsed_names.append(f.name)
                except Exception:
                    pass
        for entry, name in zip(entries, parsed_names):
            entry["_l1_file"] = name
        return entries

    def _entry_node(self, entry: dict) -> Optional[str]:
        """从一条 history 记录提取它所属的教学节点名。

        权威来源：framework.learner.node_stage（新版 steward 每回合写入）；
        兼容框架被扁平序列化的旧格式。找不到返回 None（由 _assign_nodes 兜底）。
        """
        fw = entry.get("framework")
        if isinstance(fw, dict):
            learner = fw.get("learner")
            if isinstance(learner, dict) and learner.get("node_stage"):
                return str(learner["node_stage"])
            if fw.get("node_stage"):
                return str(fw["node_stage"])
        return None

    def _assign_nodes(self, entries: list[dict]) -> list[str]:
        """为每条 L1 事件确定所属节点（确定性）。

        记录自带节点名则采用；缺失时向前继承最近一次已知节点
        （线性推进下这是安全启发式），仍无则归入「未标注」。
        """
        nodes: list[str] = []
        current: Optional[str] = None
        for e in entries:
            node = self._entry_node(e)
            if node:
                current = node
            nodes.append(current or "未标注")
        return nodes

    # ── L2 节点摘要 ──

    def consolidate_node(self, node_stage: str) -> dict:
        """把某节点的 L1 事件综合成 L2 摘要并写文件（mock/确定性模式）。

        规则统计：
        - 该节点回合数、起止时间戳
        - 判分结果（从 responses 的判分工具结果提取 correctness，
          JUDGE_TOOLS = evaluate_answer / mastery_assess）
        - 用户发言长度、情绪信号词（不会/太难/烦 等）
        - 偏离记录（framework.deviations 的 reason）

        生成结构化事实条目并逐条引用 L1 文件名与时间戳，写入
        memory/L2/node_{节点}.md（Markdown + 末尾 JSON 结构化块）。

        Args:
            node_stage: 教学节点名（如「极限概念」）。

        Returns:
            写入的摘要 dict（含 written 标记；节点无事件时不写文件）。
        """
        l1 = self.read_l1()
        nodes = self._assign_nodes(l1)
        pairs = [
            (e, e.get("_l1_file", ""))
            for e, n in zip(l1, nodes)
            if n == node_stage
        ]
        summary = self._summarize_node(node_stage, pairs)
        if summary["turns"] > 0:
            summary["written"] = True
            self._write_l2_doc(summary)
        else:
            summary["written"] = False
        return summary

    def _summarize_node(self, node_stage: str, pairs: list) -> dict:
        """确定性规则：把 (entry, l1_file) 列表综合成节点摘要 dict。"""
        facts: list[str] = []
        evaluations: list[float] = []
        user_msgs: list[dict] = []
        deviation_reports: list[dict] = []
        emotion_counts: dict[str, int] = defaultdict(int)
        total_msg_len = 0
        timestamps: list[str] = []

        for entry, l1_file in pairs:
            ts = str(entry.get("timestamp") or l1_file)
            timestamps.append(ts)
            user = (entry.get("user") or "").strip()
            user_msgs.append({"text": user, "len": len(user), "l1": l1_file, "timestamp": ts})
            total_msg_len += len(user)

            # 事实 1：用户发言 + 情绪信号
            signals = [w for w in EMOTION_SIGNALS if w in user]
            for s in signals:
                emotion_counts[s] += 1
            line = f"- [L1: {l1_file}] 学习者发言「{_truncate(user)}」（{len(user)} 字）"
            if signals:
                line += f"｜情绪信号：{'/'.join(signals)}"
            facts.append(line)

            # 事实 2：判分（evaluate_answer / mastery_assess 工具结果）
            for resp in entry.get("responses") or []:
                if resp.get("type") == "tool_call" and resp.get("tool") in JUDGE_TOOLS:
                    result = resp.get("tool_result") or {}
                    correctness = result.get("correctness")
                    if correctness is not None:
                        evaluations.append(float(correctness))
                        found = result.get("found") or []
                        missing = result.get("missing") or []
                        facts.append(
                            f"- [L1: {l1_file}] {resp['tool']} 判分：correctness={correctness:.2f}，"
                            f"命中概念：{'、'.join(found) or '无'}，缺失概念：{'、'.join(missing) or '无'}"
                        )

            # 事实 3：偏离报告（report_deviation 的 reason）
            fw = entry.get("framework")
            if isinstance(fw, dict):
                for dev in fw.get("deviations") or []:
                    deviation_reports.append(dict(dev))
                    reason = _truncate(dev.get("reason") or "")
                    facts.append(
                        f"- [L1: {l1_file}] 偏离报告：reason=「{reason}」，"
                        f"target={dev.get('target') or '未指定'}"
                    )

        n_eval = len(evaluations)
        avg_correctness = round(sum(evaluations) / n_eval, 3) if n_eval else None
        success_turns = sum(1 for c in evaluations if c >= SUCCESS_THRESHOLD)
        success_rate = round(success_turns / n_eval, 3) if n_eval else None

        return {
            "node": node_stage,
            "turns": len(pairs),
            "start_ts": timestamps[0] if timestamps else None,
            "end_ts": timestamps[-1] if timestamps else None,
            "avg_user_msg_len": round(total_msg_len / len(pairs), 1) if pairs else 0.0,
            "evaluations": [round(c, 3) for c in evaluations],
            "avg_correctness": avg_correctness,
            "success_turns": success_turns,
            "success_rate": success_rate,
            "emotion_counts": dict(emotion_counts),
            "deviations": deviation_reports,
            "user_messages": user_msgs,
            "facts": facts,
        }

    def _write_l2_doc(self, summary: dict):
        """把节点摘要写成 L2 Markdown（标题 + 元信息 + 事实条目 + JSON 块）。"""
        lines = [
            f"# {summary['node']}",
            "",
            "## 元信息",
            f"- 节点：{summary['node']}",
            f"- 起始时间：{summary['start_ts'] or '—'}",
            f"- 结束时间：{summary['end_ts'] or '—'}",
            f"- 回合数：{summary['turns']}",
            f"- 生成方式：{GENERATION_MODE}",
            "",
            "## 事实条目（引用 L1 事件流）",
        ]
        lines += summary["facts"] if summary["facts"] else ["- （该节点暂无事实条目）"]
        lines += [
            "",
            "## 统计",
            f"- 平均判分（correctness）：{summary['avg_correctness'] if summary['avg_correctness'] is not None else '无判分记录'}",
            f"- 成功回合：{summary['success_turns']}/{len(summary['evaluations'])}"
            + (f"（成功率 {summary['success_rate']}）" if summary["success_rate"] is not None else "（无判分记录）"),
            f"- 平均用户发言长度：{summary['avg_user_msg_len']} 字",
        ]
        if summary["emotion_counts"]:
            counts = " / ".join(f"{k}×{v}" for k, v in summary["emotion_counts"].items())
            lines.append(f"- 情绪信号计数：{counts}")
        if summary["deviations"]:
            lines.append(f"- 偏离次数：{len(summary['deviations'])}")
        lines += ["", "## 结构化数据（机器可读，人工可审计）", "```json"]
        lines.append(json.dumps(summary, ensure_ascii=False, indent=2))
        lines.append("```")
        self.l2_dir.mkdir(parents=True, exist_ok=True)
        (self.l2_dir / f"node_{_sanitize_filename(summary['node'])}.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    def read_l2(self) -> list[dict]:
        """读取全部 L2 节点摘要（按文件名排序，解析回 dict）。"""
        if not self.l2_dir.exists():
            return []
        docs: list[dict] = []
        for f in sorted(self.l2_dir.glob("node_*.md")):
            data = self._parse_doc(f)
            if data is not None:
                docs.append(data)
        return docs

    # ── L3 综合画像 ──

    def synthesize_profile(self) -> dict:
        """汇总所有 L2 生成 L3 画像 profile.md（mock/确定性模式）。

        确定性规则：
        - 薄弱环节 = L2 中平均判分（correctness）最低的节点；
        - 学习偏好 = 从用户发言提取的风格信号（主动提问/偏好示例/情绪表达…）；
        - 高光时刻 = 判分 >= 0.6 的成功回合；
        - 学习节奏 = 各节点回合数与平均发言长度。

        每条画像条目附 (L2: {节点}) 溯源；数据截至时间取 L1 最新事件时间戳
        （而非当前墙钟，保证同输入同输出）。
        """
        l2_docs = self.read_l2()
        profile = self._synthesize_profile_rule(l2_docs)
        if l2_docs:
            profile["written"] = True
            self._write_profile_doc(profile)
        else:
            profile["written"] = False
        return profile

    def _synthesize_profile_rule(self, l2_docs: list[dict]) -> dict:
        """确定性规则：把 L2 摘要列表综合成画像 dict。"""
        # ── 薄弱环节：按 (平均判分升序, 回合数降序) 排序，取最低者 ──
        ranked = sorted(
            [d for d in l2_docs if d.get("avg_correctness") is not None],
            key=lambda d: (d["avg_correctness"], -(d.get("turns") or 0)),
        )
        weakness: list[dict] = []
        for d in ranked:
            weakness.append({
                "node": d["node"],
                "avg_correctness": d["avg_correctness"],
                "success_rate": d.get("success_rate"),
                "success_turns": d.get("success_turns", 0),
                "n_judged": len(d.get("evaluations") or []),
                "turns": d.get("turns", 0),
                "l2_trace": f"(L2: {d['node']})",
            })

        # ── 学习偏好：聚合全部用户发言的风格信号 ──
        pref_counter: dict[str, int] = defaultdict(int)
        pref_examples: dict[str, list[str]] = defaultdict(list)
        all_msgs: list[str] = []
        for d in l2_docs:
            for m in d.get("user_messages", []):
                text = m.get("text", "")
                all_msgs.append(text)
                for label, signals in STYLE_PREFERENCE_RULES:
                    if any(s in text for s in signals):
                        pref_counter[label] += 1
                        shown = _truncate(text)
                        if len(pref_examples[label]) < 3 and shown not in pref_examples[label]:
                            pref_examples[label].append(shown)
        style: list[dict] = []
        for label, count in sorted(pref_counter.items(), key=lambda kv: -kv[1]):
            style.append({
                "label": label,
                "count": count,
                "examples": pref_examples[label],
                "l2_trace": f"(L2: {'、'.join(d['node'] for d in l2_docs)})",
            })
        # 表达篇幅倾向
        if all_msgs:
            avg_len = sum(len(m) for m in all_msgs) / len(all_msgs)
            if avg_len < 12:
                tendency = "简洁表达（平均发言不足 12 字），偏好短句互动"
            elif avg_len > 40:
                tendency = "详细表达（平均发言超 40 字），偏好展开论述"
            else:
                tendency = "中等篇幅表达"
            style.append({
                "label": "表达篇幅",
                "count": len(all_msgs),
                "examples": [tendency],
                "l2_trace": f"(L2: {'、'.join(d['node'] for d in l2_docs)})",
            })

        # ── 学习节奏：每节点回合数 + 平均发言长度 ──
        pace: list[dict] = []
        for d in l2_docs:
            pace.append({
                "node": d["node"],
                "turns": d.get("turns", 0),
                "avg_user_msg_len": d.get("avg_user_msg_len", 0.0),
                "emotion_counts": d.get("emotion_counts", {}),
                "l2_trace": f"(L2: {d['node']})",
            })

        # ── 高光时刻：判分 >= 0.6 的成功回合 ──
        highlights: list[dict] = []
        for d in l2_docs:
            evals = d.get("evaluations") or []
            for i, c in enumerate(evals, start=1):
                if c >= SUCCESS_THRESHOLD:
                    highlights.append({
                        "node": d["node"],
                        "round": i,
                        "correctness": c,
                        "l2_trace": f"(L2: {d['node']})",
                    })

        # 数据截至时间：取 L1 最新事件时间戳（确定性，不取墙钟）
        end_ts = max((d.get("end_ts") or "" for d in l2_docs), default=None)

        return {
            "room_id": self.room_id,
            "as_of": end_ts,
            "l2_nodes": [d["node"] for d in l2_docs],
            "weakness": weakness,
            "preferences": style,
            "pace": pace,
            "highlights": highlights,
            "total_turns": sum(d.get("turns", 0) for d in l2_docs),
        }

    def _write_profile_doc(self, profile: dict):
        """把画像写成 L3 profile.md（各小节条目附 (L2: {节点}) 溯源）。"""
        lines = [
            "# 学习者画像",
            "",
            "> 房间：{room_id} ｜ 综合 {n} 个节点的 L2 摘要 ｜ 数据截至：{as_of}".format(
                room_id=profile["room_id"],
                n=len(profile["l2_nodes"]),
                as_of=profile.get("as_of") or "—",
            ),
            "",
            "## 学习偏好",
        ]
        if profile["preferences"]:
            for p in profile["preferences"]:
                ex = "；".join(p["examples"][:2]) if p["examples"] else ""
                lines.append(f"- {p['label']}：出现 {p['count']} 次（如「{ex}」）{p['l2_trace']}")
        else:
            lines.append("- 暂无足够风格信号（样本过少）")
        lines += ["", "## 薄弱环节"]
        if profile["weakness"]:
            for w in profile["weakness"]:
                lines.append(
                    f"- {w['node']}：平均判分 {w['avg_correctness']}，"
                    f"成功回合 {w['success_turns']}/{w['n_judged']}（成功率 {w['success_rate']}） {w['l2_trace']}"
                )
        else:
            lines.append("- 暂无判分数据，无法判定薄弱环节")
        lines += ["", "## 学习节奏"]
        for p in profile["pace"]:
            lines.append(
                f"- 节点「{p['node']}」：{p['turns']} 回合，平均发言 {p['avg_user_msg_len']} 字 {p['l2_trace']}"
            )
        lines += ["", "## 高光时刻"]
        if profile["highlights"]:
            for h in profile["highlights"]:
                lines.append(
                    f"- 第 {h['round']} 回合判分 {h['correctness']}（成功）{h['l2_trace']}"
                )
        else:
            lines.append("- 暂无成功判分回合（可安排复习重建信心）")
        lines += ["", "## 结构化数据（机器可读，人工可审计）", "```json"]
        lines.append(json.dumps(profile, ensure_ascii=False, indent=2))
        lines.append("```")
        self.l3_dir.mkdir(parents=True, exist_ok=True)
        (self.l3_dir / "profile.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def read_profile(self) -> Optional[dict]:
        """读取 L3 画像（不存在返回 None，解析回 dict）。"""
        path = self.l3_dir / "profile.md"
        if not path.exists():
            return None
        return self._parse_doc(path)

    # ── 通用解析 ──

    @staticmethod
    def _parse_doc(path: Path) -> Optional[dict]:
        """解析 Markdown 文档末尾的 ```json 结构化块，返回 dict。"""
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return None
        blocks = re.findall(r"```json\n(.*?)\n```", text, re.S)
        if not blocks:
            return None
        try:
            return json.loads(blocks[-1])
        except json.JSONDecodeError:
            return None

    # ── LLM 预留接口（骨架） ──

    def consolidate_node_llm(self, node_stage: str, l1_events: list[dict]) -> Optional[dict]:
        """LLM 版节点摘要 —— 接口骨架，当前复用规则版。

        将来实现：用 agora.agents.llm 的 create_llm 构造客户端，把 l1_events
        喂给模型生成更细腻的 L2 摘要（如概念误区、学习者原话引用的教学建议），
        再调用 _write_l2_doc 落盘。启用 LLM 后仍需保留规则版作为降级路径
        （_fallback_think 原则：不能有 API key 才能工作的路径）。
        为保持确定性且不引入 LLM 依赖/成本，当前直接返回规则版结果。
        """
        # 占位：以事件列表模拟当前房间 L1 再走规则版（无 LLM 调用）
        pairs = [(e, e.get("_l1_file", "")) for e in l1_events]
        return self._summarize_node(node_stage, pairs)

    def synthesize_profile_llm(self, l2_docs: list[dict]) -> Optional[dict]:
        """LLM 版综合画像 —— 接口骨架，当前复用规则版。

        将来实现：把 read_l2() 的全部摘要喂给模型，生成更有洞察的画像
        （如可操作的学习策略建议、下一步复习计划），再调用 _write_profile_doc。
        启用 LLM 后仍需保留规则版降级路径；当前直接返回规则版结果。
        """
        return self._synthesize_profile_rule(l2_docs)
