"""Remote Extension"""
import asyncio
import json
from typing import Any, Dict, Optional, List
from loguru import logger

import httpx
from websockets.asyncio.client import ClientConnection


class RemoteTrigger:
    """远程触发器"""

    def __init__(
        self,
        webhook_url: str,
        timeout: int = 30
    ):
        self.webhook_url = webhook_url
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout)

    async def trigger_event(
        self,
        event_name: str,
        data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """触发事件"""
        payload = {
            "event": event_name,
            "timestamp": asyncio.get_event_loop().time(),
            "data": data or {}
        }

        logger.info(f"📤 Triggering event: {event_name}")

        try:
            response = await self.client.post(
                self.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"}
            )

            if response.status_code >= 400:
                logger.error(f"❌ Webhook error: {response.status_code}")
                return {"status": "error", "status_code": response.status_code}

            result = response.json() if response.content else {}
            logger.info(f"✅ Event triggered successfully")

            return {
                "status": "success",
                "status_code": response.status_code,
                "response": result
            }

        except httpx.TimeoutException:
            logger.error(f"❌ Webhook timeout")
            return {"status": "error", "reason": "timeout"}
        except Exception as e:
            logger.error(f"❌ Failed to trigger webhook: {e}")
            return {"status": "error", "reason": str(e)}

    async def close(self) -> None:
        """关闭客户端"""
        await self.client.aclose()


class RemoteCommand:
    """远程命令"""

    def __init__(self, server_url: str):
        self.server_url = server_url.rstrip('/')
        self.client = httpx.AsyncClient(timeout=60.0)

    async def execute_command(
        self,
        command: str,
        **kwargs
    ) -> Dict[str, Any]:
        """执行远程命令"""
        url = f"{self.server_url}/api/command"

        payload = {
            "command": command,
            "parameters": kwargs
        }

        logger.info(f"🚀 Executing remote command: {command}")

        try:
            response = await self.client.post(url, json=payload)

            if response.status_code >= 400:
                logger.error(f"❌ Command error: {response.status_code}")
                return {"status": "error", "status_code": response.status_code}

            result = response.json() if response.content else {}
            logger.info(f"✅ Command executed successfully")

            return {
                "status": "success",
                "status_code": response.status_code,
                "result": result
            }

        except Exception as e:
            logger.error(f"❌ Failed to execute command: {e}")
            return {"status": "error", "reason": str(e)}

    async def execute_function(
        self,
        function_name: str,
        **kwargs
    ) -> Dict[str, Any]:
        """执行远程函数"""
        url = f"{self.server_url}/api/function"

        payload = {
            "function": function_name,
            "parameters": kwargs
        }

        logger.info(f"🔧 Executing remote function: {function_name}")

        try:
            response = await self.client.post(url, json=payload)

            if response.status_code >= 400:
                logger.error(f"❌ Function error: {response.status_code}")
                return {"status": "error", "status_code": response.status_code}

            result = response.json() if response.content else {}
            logger.info(f"✅ Function executed successfully")

            return {
                "status": "success",
                "status_code": response.status_code,
                "result": result
            }

        except Exception as e:
            logger.error(f"❌ Failed to execute function: {e}")
            return {"status": "error", "reason": str(e)}

    async def get_status(self) -> Dict[str, Any]:
        """获取远程服务状态"""
        url = f"{self.server_url}/api/status"

        try:
            response = await self.client.get(url)
            logger.info(f"✅ Retrieved remote status")

            return {
                "status": "success",
                "status_code": response.status_code,
                "data": response.json() if response.content else {}
            }

        except Exception as e:
            logger.error(f"❌ Failed to get status: {e}")
            return {"status": "error", "reason": str(e)}

    async def close(self) -> None:
        """关闭客户端"""
        await self.client.aclose()


class WebSocketClient:
    """WebSocket 客户端"""

    def __init__(
        self,
        ws_url: str,
        reconnect_interval: int = 5
    ):
        self.ws_url = ws_url
        self.reconnect_interval = reconnect_interval
        self.connection: Optional[ClientConnection] = None
        self._connected = False
        self._callbacks = {}

    async def connect(self) -> bool:
        """连接到 WebSocket"""
        try:
            from websockets.asyncio.client import connect

            self.connection = await connect(self.ws_url)

            self._connected = True
            logger.info(f"✅ Connected to WebSocket: {self.ws_url}")

            # 开始接收消息
            asyncio.create_task(self._receive_messages())

            return True

        except Exception as e:
            logger.error(f"❌ Failed to connect to WebSocket: {e}")
            return False

    async def disconnect(self) -> None:
        """断开连接"""
        if self.connection:
            await self.connection.close()
            self._connected = False
            logger.info(f"🔌 Disconnected from WebSocket")

    async def _receive_messages(self) -> None:
        """接收消息"""
        try:
            while self._connected:
                message = await self.connection.recv()

                try:
                    data = json.loads(message)

                    # 调用注册的回调
                    event_type = data.get("type") or data.get("event")
                    if event_type and event_type in self._callbacks:
                        await self._callbacks[event_type](data)

                except json.JSONDecodeError:
                    logger.warning(f"⚠️  Invalid JSON: {message}")

        except Exception as e:
            logger.error(f"❌ Error receiving messages: {e}")
            self._connected = False

    async def send_message(
        self,
        message_type: str,
        data: Optional[Dict[str, Any]] = None
    ) -> bool:
        """发送消息"""
        if not self._connected or not self.connection:
            logger.error(f"❌ Not connected to WebSocket")
            return False

        try:
            payload = {
                "type": message_type,
                "data": data or {}
            }

            await self.connection.send(json.dumps(payload))
            logger.debug(f"📩 Sent message: {message_type}")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to send message: {e}")
            return False

    def on_message(self, event_type: str, callback: Callable) -> None:
        """注册消息回调"""
        self._callbacks[event_type] = callback

    def remove_callback(self, event_type: str) -> None:
        """移除消息回调"""
        if event_type in self._callbacks:
            del self._callbacks[event_type]
