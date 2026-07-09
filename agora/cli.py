"""
Agora CLI 入口
"""

import click
import uvicorn
from pathlib import Path

from agora.steward import Steward
from agora.kernel.fs import AgoraFS


@click.group()
def main():
    """Agora · 自学操作系统 · Phase 1 琥珀时代"""
    pass


@main.command()
@click.option("--host", default="0.0.0.0", help="绑定地址")
@click.option("--port", default=8000, help="端口")
def serve(host, port):
    """启动 Web 服务"""
    print(f"🚀 Agora 启动中... http://{host}:{port}")
    uvicorn.run("agora.server:app", host=host, port=port, reload=True)


@main.command()
def init():
    """初始化 .agora/ 目录"""
    fs = AgoraFS()
    fs._ensure_dirs()
    print(f"✅ .agora/ 已初始化: {fs.root}")


@main.command()
def rooms():
    """列出所有房间"""
    fs = AgoraFS()
    steward = Steward(fs=fs)
    rooms = steward.list_rooms()
    if not rooms:
        print("📭 还没有房间，使用 'agora serve' 启动后在 Web 界面创建")
        return
    for r in rooms:
        status = r.get("status", "?")
        domain = r.get("domain", "?")
        stage = r.get("current_stage", 0)
        print(f"  [{status}] {domain} (阶段 {stage}) — {r['id']}")


@main.command()
@click.argument("template_id")
def create(template_id):
    """从模板创建房间"""
    steward = Steward(blueprints_dir=Path("blueprints"))
    try:
        room = steward.create_room(template_id)
        print(f"✅ 房间已创建: {room.domain} ({room.id})")
    except ValueError as e:
        print(f"❌ {e}")


if __name__ == "__main__":
    main()
