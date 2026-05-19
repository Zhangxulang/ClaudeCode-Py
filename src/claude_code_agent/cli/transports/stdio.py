"""Stdio Transport"""
import sys
import json
import asyncio
from typing import Any, Dict, Optional
from loguru import logger

from ...agent.runtime import AgentRuntime, AgentConfig


class StdioTransport:
    """Stdio 传输层"""

    def __init__(self):
        self.agent_runtime: Optional[AgentRuntime] = None
        self.config = AgentConfig()
        self.session_id: Optional[str] = None

    async def start(self) -> None:
        """启动 Stdio 服务器"""
        logger.info("🚀 Starting Stdio transport server...")

        # 创建 Agent 运行时
        self.agent_runtime = AgentRuntime(self.config)

        logger.info("✅ Stdio transport started")

        # 处理输入
        await self._process_input()

    async def stop(self) -> None:
        """停止 Stdio 服务器"""
        logger.info("⏹️  Stopping Stdio transport server...")

        if self.agent_runtime:
            await self.agent_runtime._cleanup()

        logger.info("✅ Stdio transport stopped")

    async def _process_input(self) -> None:
        """处理标准输入"""
        try:
            while True:
                # 读取 JSON 输入
                line = await asyncio.to_thread(sys.stdin.readline)

                if not line:
                    # EOF
                    break

                line = line.strip()
                if not line:
                    continue

                # 解析 JSON
                try:
                    data = json.loads(line)
                    response = await self._handle_request(data)
                    await asyncio.to_thread(sys.stdout.write, json.dumps(response) + "\n")
                    await asyncio.to_thread(sys.stdout.flush)

                except json.JSONDecodeError as e:
                    logger.error(f"❌ Invalid JSON: {e}")
                    error_response = {
                        "error": "Invalid JSON",
                        "details": str(e)
                    }
                    await asyncio.to_thread(sys.stdout.write, json.dumps(error_response) + "\n")
                    await asyncio.to_thread(sys.stdout.flush)

        except KeyboardInterrupt:
            logger.info("⚠️  Received interrupt signal")
        except Exception as e:
            logger.error(f"❌ Error processing input: {e}")
            raise

    async def _handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理请求"""
        request_id = request.get("request_id")
        method = request.get("method")

        logger.info(f"📩 Received request: {method}")

        try:
            if method == "initialize":
                return await self._handle_initialize(request)
            elif method == "agent/execute":
                return await self._handle_execute(request)
            elif method == "agent/new_session":
                return await self._handle_new_session(request)
            elif method == "agent/get_sessions":
                return await self._handle_get_sessions(request)
            elif method == "agent/stop":
                return await self._handle_stop(request)
            else:
                return {
                    "error": f"Unknown method: {method}",
                    "code": 400
                }

        except Exception as e:
            logger.error(f"❌ Error handling request: {e}")
            return {
                "error": str(e),
                "code": 500
            }

    async def _handle_initialize(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理初始化请求"""
        params = request.get("params", {})

        # 从参数创建配置
        config = AgentConfig(
            model=params.get("model", self.config.model),
            provider=params.get("provider", self.config.provider),
            max_iterations=params.get("max_iterations", self.config.max_iterations),
            timeout=params.get("timeout", self.config.timeout),
            verbose=params.get("verbose", self.config.verbose),
            stream=params.get("stream", self.config.stream)
        )

        self.config = config

        # 创建会话 ID（如果有）
        self.session_id = params.get("session_id")

        return {
            "request_id": request.get("request_id"),
            "result": {
                "agent_id": "agent_" + str(asyncio.get_event_loop().time()),
                "session_id": self.session_id,
                "capabilities": {
                    "execute": True,
                    "stream": self.config.stream,
                    "sessions": True
                }
            },
            "status": "success"
        }

    async def _handle_execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理执行请求"""
        prompt = request.get("params", {}).get("prompt")

        if not prompt:
            return {
                "request_id": request.get("request_id"),
                "error": "Missing required parameter: prompt",
                "code": 400
            }

        try:
            # 执行 Agent
            messages = await self.agent_runtime.execute(prompt)

            return {
                "request_id": request.get("request_id"),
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
            return {
                "request_id": request.get("request_id"),
                "error": str(e),
                "code": 500
            }

    async def _handle_new_session(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理创建会话请求"""
        params = request.get("params", {})

        session_id = params.get("session_id")

        # 创建会话
        from ...services.SessionMemory import SessionMemoryManager
        manager = SessionMemoryManager()
        new_session_id = manager.create_session(session_id)

        return {
            "request_id": request.get("request_id"),
            "result": {
                "session_id": new_session_id
            },
            "status": "success"
        }

    async def _handle_get_sessions(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理获取会话列表请求"""
        from ...services.SessionMemory import SessionMemoryManager

        manager = SessionMemoryManager()
        sessions = manager.list_sessions()

        return {
            "request_id": request.get("request_id"),
            "result": {
                "sessions": sessions
            },
            "status": "success"
        }

    async def _handle_stop(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理停止请求"""
        await self.stop()

        return {
            "request_id": request.get("request_id"),
            "result": {
                "message": "Agent stopped"
            },
            "status": "success"
        }
