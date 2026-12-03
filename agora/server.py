"""
Agora FastAPI Server
====================
提供 REST API 和 WebSocket 端点，供 Vue 3 前端调用。
"""

import os
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agora.steward import Steward

# 蓝图模板目录
BLUEPRINTS_DIR = Path(__file__).parent.parent / "blueprints"

# LLM 配置（从环境变量读取）
LLM_PROVIDER = os.getenv("AGORA_LLM_PROVIDER", "mock")
LLM_MODEL = os.getenv("AGORA_LLM_MODEL", "")

app = FastAPI(title="Agora · Self-Learning OS", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

steward = Steward(
    blueprints_dir=BLUEPRINTS_DIR,
    llm_provider=LLM_PROVIDER,
    llm_model=LLM_MODEL,
    verbose=True,
)


# ── Models ──

class CreateRoomRequest(BaseModel):
    template_id: str


class LearnRequest(BaseModel):
    message: str


# ── REST API ──

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": "0.1.0",
        "llm_provider": LLM_PROVIDER,
        "agent_mode": True,
    }


@app.get("/api/templates")
def list_templates():
    """列出所有可用的蓝图模板"""
    return {"success": True, "templates": steward.list_templates()}


@app.get("/api/templates/{template_id}")
def get_template(template_id: str):
    """获取模板详情"""
    bp = steward.get_blueprint(template_id)
    if not bp:
        return {"success": False, "error": "模板不存在"}
    return {"success": True, "blueprint": bp}


@app.get("/api/rooms")
def list_rooms():
    """列出所有房间"""
    return {"success": True, "rooms": steward.list_rooms()}


@app.post("/api/rooms")
def create_room(req: CreateRoomRequest):
    """创建新房间"""
    try:
        room = steward.create_room(req.template_id)
        return {"success": True, "room": room.model_dump()}
    except ValueError as e:
        return {"success": False, "error": str(e)}


@app.get("/api/rooms/{room_id}/memory")
def get_memory(room_id: str):
    """三层记忆：L2 节点摘要 + L3 学习者画像（文件式可审计）"""
    from agora.kernel.memory import MemoryStore
    store = MemoryStore(steward.fs, room_id)
    try:
        l2 = store.read_l2()
        profile = store.read_profile()
    except Exception as e:
        return {"success": False, "error": str(e)}
    return {"success": True, "l2": l2, "profile": profile}


@app.get("/api/rooms/{room_id}/framework")
def get_framework(room_id: str):
    """方法论框架全量详情（阶段协议 / 领域指南 / 学习者状态 / 偏离历史）"""
    fw = steward.get_framework(room_id)
    if not fw:
        return {"success": False, "error": "房间不存在或已完成"}
    return {"success": True, "framework": fw}


@app.get("/api/rooms/{room_id}")
def get_room(room_id: str):
    """获取房间状态"""
    room = steward.get_room(room_id)
    if not room:
        return {"success": False, "error": "房间不存在"}
    return {"success": True, "room": room.model_dump()}


@app.post("/api/rooms/{room_id}/learn")
def start_learn(room_id: str):
    """开始学习会话"""
    try:
        ctx = steward.start_learning(room_id)
        return {"success": True, **ctx}
    except ValueError as e:
        return {"success": False, "error": str(e)}


@app.post("/api/rooms/{room_id}/step")
def learn_step(room_id: str, req: LearnRequest):
    """处理一步学习交互"""
    try:
        result = steward.learn_step(room_id, req.message)
        return {"success": True, **result}
    except ValueError as e:
        return {"success": False, "error": str(e)}


# ── WebSocket (实时教学对话) ──

@app.websocket("/ws/{room_id}")
async def websocket_learn(websocket: WebSocket, room_id: str):
    await websocket.accept()
    try:
        # 先发送当前状态
        ctx = steward.start_learning(room_id)
        await websocket.send_json({"type": "context", **ctx})

        while True:
            data = await websocket.receive_json()
            msg = data.get("message", "")
            if not msg:
                continue

            result = steward.learn_step(room_id, msg)
            await websocket.send_json({"type": "response", **result})

    except WebSocketDisconnect:
        pass


# ── Static files (Vue 3 frontend, production only) ──
WEB_DIR = Path(__file__).parent.parent / "web" / "dist"
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="static")
