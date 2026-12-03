""".agora/ 文件系统管理器

管理本地 .agora/ 目录下的所有文件：
~/.agora/
├── steward/global_profile.json    # 用户总画像
├── registry/components.json       # 社区组件注册表缓存
├── rooms/                         # 学习房间
│   └── {room_id}/
│       ├── room.json              # 房间状态
│       ├── blueprint.yaml         # 蓝图
│       ├── history/              # 交互日志
│       └── knowledge/            # 向量存储缓存
└── components/                    # 本地安装的社区组件
"""

import os
import json
import yaml
from pathlib import Path
from typing import Optional

DEFAULT_AGORA_DIR = Path.home() / ".agora"


class AgoraFS:
    """.agora/ 文件系统管理器"""

    def __init__(self, root: Path = DEFAULT_AGORA_DIR):
        self.root = Path(root)
        self._ensure_dirs()

    def _ensure_dirs(self):
        """确保所有必要目录存在"""
        dirs = [
            self.root / "steward",
            self.root / "registry",
            self.root / "rooms",
            self.root / "components",
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    # ── Profile ──

    @property
    def profile_path(self) -> Path:
        return self.root / "steward" / "global_profile.json"

    def load_profile(self) -> dict:
        if self.profile_path.exists():
            return json.loads(self.profile_path.read_text())
        return {"name": "Learner", "preferred_style": "visual"}

    def save_profile(self, data: dict):
        self.profile_path.parent.mkdir(parents=True, exist_ok=True)
        self.profile_path.write_text(json.dumps(data, indent=2, ensure_ascii=False))

    # ── Rooms ──

    def room_dir(self, room_id: str) -> Path:
        return self.root / "rooms" / room_id

    def list_rooms(self) -> list[str]:
        rooms_dir = self.root / "rooms"
        if not rooms_dir.exists():
            return []
        return [d.name for d in rooms_dir.iterdir() if d.is_dir()]

    def create_room(self, room_id: str, blueprint_yaml: str):
        """创建一个新房间：写入 blueprint.yaml + 初始化 room.json"""
        room = self.room_dir(room_id)
        room.mkdir(parents=True, exist_ok=True)
        (room / "blueprint.yaml").write_text(blueprint_yaml)
        (room / "history").mkdir(exist_ok=True)
        (room / "knowledge").mkdir(exist_ok=True)

    def load_blueprint(self, room_id: str) -> Optional[dict]:
        """读取房间的 blueprint.yaml"""
        bp_path = self.room_dir(room_id) / "blueprint.yaml"
        if not bp_path.exists():
            return None
        return yaml.safe_load(bp_path.read_text())

    def load_room_state(self, room_id: str) -> Optional[dict]:
        """读取房间状态"""
        state_path = self.room_dir(room_id) / "room.json"
        if not state_path.exists():
            return None
        return json.loads(state_path.read_text())

    def save_room_state(self, room_id: str, state: dict):
        """保存房间状态"""
        state_path = self.room_dir(room_id) / "room.json"
        state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False))

    def append_history(self, room_id: str, entry: dict):
        """追加一条交互历史"""
        import time
        ts = int(time.time())
        hist_dir = self.room_dir(room_id) / "history"
        hist_dir.mkdir(exist_ok=True)
        (hist_dir / f"{ts}.json").write_text(json.dumps(entry, ensure_ascii=False))

    def load_history(self, room_id: str, limit: int = 50) -> list[dict]:
        """读取最近的交互历史"""
        hist_dir = self.room_dir(room_id) / "history"
        if not hist_dir.exists():
            return []
        files = sorted(hist_dir.glob("*.json"), reverse=True)[:limit]
        entries = []
        for f in files:
            try:
                entries.append(json.loads(f.read_text()))
            except Exception:
                pass
        return list(reversed(entries))

    # ── Memory（三层记忆 L1/L2/L3） ──

    def memory_dir(self, room_id: str) -> Path:
        """房间记忆根目录（三层记忆的容器）。

        由 agora/kernel/memory.py 的 MemoryStore 使用，从本目录派生三个子目录：
        - memory/L1/ —— L1 事件流（指针可选，实际直接复用 history/）
        - memory/L2/ —— 按教学节点组织的 L2 事实摘要（引用 L1 文件名）
        - memory/L3/ —— 跨 L2 综合的学习者画像 profile.md

        只新增本方法，不改动任何已有方法的行为。
        """
        return self.room_dir(room_id) / "memory"

    # ── Blueprints catalog ──

    def list_templates(self, catalog_dir: Path) -> list[dict]:
        """列出可用的蓝图模板"""
        if not catalog_dir.exists():
            return []
        templates = []
        for f in sorted(catalog_dir.glob("*.yaml")):
            try:
                data = yaml.safe_load(f.read_text())
                data["_id"] = f.stem
                templates.append(data)
            except Exception:
                pass
        return templates
