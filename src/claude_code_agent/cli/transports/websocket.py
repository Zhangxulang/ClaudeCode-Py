"""WebSocket Transport"""
import asyncio
import json
import uuid
from typing import Any, Dict, Optional
from loguru import logger

import websockets
from websockets.server import WebSocketServerProtocol

from ...agent.runtime import AgentRuntime, AgentConfig


class WebSocketTransport:
    """WebSocket 传输层"""

    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.agent_runtime: Optional[AgentRuntime] = None
        self.clients: Dict[str, WebSocketServerProtocol] = {}
        self.config = AgentConfig()
        self.session_id: Optional[str] = None

    async def start(self) -> None:
        """启动 WebSocket 服务器"""
        logger.info(f"🚀 Starting WebSocket server on {self.host}:{self.port}...")

        async with websockets.serve(self._handle_client, self.host, self.port):
            logger.info("✅ WebSocket server started")
            await asyncio.Future()  # Run forever

    async def stop(self) -> None:
        """停止 WebSocket 服务器"""
        logger.info("⏹️  Stopping WebSocket server...")

        # 关闭所有客户端连接
        for client_id, client in self.clients.items():
            try:
                await client.close()
            except Exception as e:
                logger.warning(f"⚠️  Error closing client {client_id}: {e}")

        self.clients.clear()

        logger.info("✅ WebSocket server stopped")

    async def _handle_client(self, websocket: WebSocketServerProtocol, path: str) -> None:
        """处理客户端连接"""
        client_id = str(uuid.uuid4())

        self.clients[client_id] = websocket
        logger.info(f"🔌 New client connected: {client_id}")

        try:
            # 发送连接确认
            await self._send_message(client_id, {
                "type": "connected",
                "client_id": client_id
            })

            # 接收消息
            async for message in websocket:
                try:
                    data = json.loads(message)
                    response = await self._handle_message(data, client_id)
                    await self._send_message(client_id, response)
                except json.JSONDecodeError as e:
                    await self._send_error(client_id, "Invalid JSON", str(e))
                except Exception as e:
                    await self._send_error(client_id, "Error processing message", str(e))

        except websockets.exceptions.ConnectionClosed:
            logger.info(f"🔌 Client disconnected: {client_id}")
        except Exception as e:
            logger.error(f"❌ Error handling client {client_id}: {e}")
        finally:
            if client_id in self.clients:
                del self.clients[client_id]

    async def _handle_message(self, message: Dict[str, Any], client_id: str) -> Dict[str, Any]:
        """处理消息"""
        msg_type = message.get("type")

        logger.info(f"📩 Received {msg_type} from {client_id}")

        try:
            if msg_type == "initialize":
                return await self._handle_initialize(message, client_id)
            elif msg_type == "agent/execute":
                return await self._handle_execute(message, client_id)
            elif msg_type == "agent/new_session":
                return await self._handle_new_session(message, client_id)
            elif msg_type == "agent/get_sessions":
                return await self._handle_get_sessions(message, client_id)
            elif msg_type == "agent/stop":
                return await self._handle_stop(message, client_id)
            elif msg_type == "agent/stream":
                return await self._handle_stream(message, client_id)
            else:
                return self._error_response(client_id, f"Unknown message type: {msg_type}", 400)

        except Exception as e:
            logger.error(f"❌ Error handling message: {e}")
            return self._error_response(client_id, str(e), 500)

    async def _handle_initialize(self, message: Dict[str, Any], client_id: str) -> Dict[str, Any]:
        """处理初始化消息"""
        params = message.get("params", {})

        # 从参数创建配置
        self.config = AgentConfig(
            model=params.get("model", self.config.model),
            provider=params.get("provider", self.config.provider),
            max_iterations=params.get("max_iterations", self.config.max_iterations),
            timeout=params.get("timeout", self.config.timeout),
            verbose=params.get("verbose", self.config.verbose),
            stream=params.get("stream", self.config.stream)
        )

        # 创建 Agent 运行时
        self.agent_runtime = AgentRuntime(self.config)

        # 创建会话 ID
        self.session_id = params.get("session_id") or f"session_{int(asyncio.get_event_loop().time())}"

        return {
            "type": "response",
            "request_id": message.get("request_id"),
            "result": {
                "agent_id": "agent_" + str(asyncio.get_event_loop().time()),
                "session_id": self.session_id,
                "server_url": f"ws://{self.host}:{self.port}"
            },
            "status": "success"
        }

    async def _handle_execute(self, message: Dict[str, Any], client_id: str) -> Dict[str, Any]:
        """处理执行消息"""
        prompt = message.get("params", {}).get("prompt")

        if not prompt:
            return self._error_response(client_id, "Missing required parameter: prompt", 400)

        try:
            # 执行 Agent
            messages = await self.agent_runtime.execute(prompt)

            return {
                "type": "response",
                "request_id": message.get("request_id"),
                "result": {
                    "messages": [
                        {
                            "type": msg.type,
                            "content": msg.content if isinstance(msg.content, str) else str(msg.content)
                        }
                        for msg in messages
                    ]
                },
                "status": "success"
            }

        except Exception as e:
            return self._error_response(client_id, str(e), 500)

    async def _handle_new_session(self, message: Dict[str, Any], client_id: str) -> Dict[str, Any]:
        """处理创建会话消息"""
        params = message.get("params", {})

        session_id = params.get("session_id")

        from ...services.SessionMemory import SessionMemoryManager
        manager = SessionMemoryManager()
        new_session_id = manager.create_session(session_id)

        return {
            "type": "response",
            "request_id": message.get("request_id"),
            "result": {
                "session_id": new_session_id
            },
            "status": "success"
        }

    async def _handle_get_sessions(self, message: Dict[str, Any], client_id: str) -> Dict[str, Any]:
        """处理获取会话列表消息"""
        from ...services.SessionMemory import SessionMemoryManager

        manager = SessionMemoryManager()
        sessions = manager.list_sessions()

        return {
            "type": "response",
            "request_id": message.get("request_id"),
            "result": {
                "sessions": sessions
            },
            "status": "success"
        }

    async def _handle_stop(self, message: Dict[str, Any], client_id: str) -> Dict[str, Any]:
        """处理停止消息"""
        await self.stop()

        return {
            "type": "response",
            "request_id": message.get("request_id"),
            "result": {
                "message": "Agent stopped"
            },
            "status": "success"
        }

    async def _handle_stream(self, message: Dict[str, Any], client_id: str) -> Dict[str, Any]:
        """处理流式执行消息"""
        prompt = message.get("params", {}).get("prompt")

        if not prompt:
            return self._error_response(client_id, "Missing required parameter: prompt", 400)

        try:
            # 流式执行
            async for chunk in self.agent_runtime.stream_response(prompt):
                await self._send_message(client_id, {
                    "type": "stream_chunk",
                    "content": chunk
                })

            return {
                "type": "response",
                "request_id": message.get("request_id"),
                "result": {
                    "message": "Stream completed"
                },
                "status": "success"
            }

        except Exception as e:
            return self._error_response(client_id, str(e), 500)

    async def _send_message(self, client_id: str, message: Dict[str, Any]) -> None:
        """发送消息给客户端"""
        if client_id not in self.clients:
            logger.warning(f"⚠️  Client not found: {client_id}")
            return

        try:
            await self.clients[client_id].send(json.dumps(message))
        except Exception as e:
            logger.error(f"❌ Error sending message to {client_id}: {e}")
            # 客户端可能已断开，从列表中移除
            if client_id in self.clients:
                del self.clients[client_id]

    async def _send_error(self, client_id: str, error: str, code: int) -> Dict[str, Any]:
        """发送错误响应"""
        return {
            "type": "error",
            "request_id": None,
            "error": error,
            "code": code
        }

    def _error_response(self, client_id: str, error: str, code: int) -> Dict[str, Any]:
        """创建错误响应"""
        return {
            "type": "error",
            "request_id": None,
            "error": error,
            "code": code
        }
