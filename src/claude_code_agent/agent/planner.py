"""Agent 规划器实现"""
from typing import Any, Dict, List, Optional, Callable
from loguru import logger

from ..models.message import Message, AssistantMessage
from .runtime import AgentConfig, AgentContext


class Planner:
    """Agent 规划器"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime
        self.context = runtime.context
        self.config = runtime.config

        # 钩子
        self.before_plan_hooks: List[Callable] = []
        self.after_plan_hooks: List[Callable] = []

    def add_before_plan_hook(self, hook: Callable) -> None:
        """添加规划前钩子"""
        self.before_plan_hooks.append(hook)
        logger.debug(f"➕ Added before-plan hook: {hook.__name__}")

    def add_after_plan_hook(self, hook: Callable) -> None:
        """添加规划后钩子"""
        self.after_plan_hooks.append(hook)
        logger.debug(f"➕ Added after-plan hook: {hook.__name__}")

    async def plan(self) -> Dict[str, Any]:
        """生成执行计划"""
        logger.info(f"🧭 Planning execution: {self.config.name}")

        try:
            # 运行规划前钩子
            await self._run_before_plan_hooks()

            # 获取用户请求
            user_request = self.context.get_user_prompt()

            # 生成计划
            plan = await self._generate_plan(user_request)

            # 运行规划后钩子
            await self._run_after_plan_hooks(plan)

            logger.info(f"✅ Plan generated: {len(plan.get('steps', []))} steps")
            return plan

        except Exception as e:
            logger.error(f"❌ Planning failed: {e}")
            raise

    async def _generate_plan(self, user_request: str) -> Dict[str, Any]:
        """生成执行计划"""
        try:
            # 调用 LLM 生成计划
            # 这里应该是调用 LLM Provider 的逻辑
            await asyncio.sleep(0.2)

            # 模拟计划
            return {
                "task": user_request[:200],
                "steps": [
                    {
                        "step_id": 1,
                        "action": "analyze",
                        "description": "Analyze the request and determine approach",
                        "tools": ["bash", "file_read"]
                    },
                    {
                        "step_id": 2,
                        "action": "execute",
                        "description": "Execute the required operations",
                        "tools": ["bash", "file_edit"]
                    },
                    {
                        "step_id": 3,
                        "action": "verify",
                        "description": "Verify the results",
                        "tools": ["file_read", "bash"]
                    }
                ],
                "estimated_duration_seconds": 30
            }

        except Exception as e:
            logger.error(f"❌ Failed to generate plan: {e}")
            return {"steps": []}

    async def _run_before_plan_hooks(self) -> None:
        """运行规划前钩子"""
        for hook in self.before_plan_hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(self.context)
                else:
                    hook(self.context)
            except Exception as e:
                logger.error(f"❌ Before-plan hook error: {e}")

    async def _run_after_plan_hooks(self, plan: Dict[str, Any]) -> None:
        """运行规划后钩子"""
        for hook in self.after_plan_hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(plan, self.context)
                else:
                    hook(plan, self.context)
            except Exception as e:
                logger.error(f"❌ After-plan hook error: {e}")

    def validate_plan(self, plan: Dict[str, Any]) -> List[str]:
        """验证计划的有效性"""
        errors = []

        # 检查必需字段
        if "steps" not in plan:
            errors.append("Missing required field: steps")

        if not isinstance(plan.get("steps"), list):
            errors.append("Steps must be a list")

        # 验证步骤
        steps = plan.get("steps", [])
        for i, step in enumerate(steps):
            if not isinstance(step, dict):
                errors.append(f"Step {i+1} is not a dictionary")
                continue

            if "step_id" not in step:
                errors.append(f"Step {i+1}: Missing step_id")
            if "action" not in step:
                errors.append(f"Step {i+1}: Missing action")
            if "description" not in step:
                errors.append(f"Step {i+1}: Missing description")

        return errors

    def filter_plan_by_tools(self, plan: Dict[str, Any], available_tools: List[str]) -> Dict[str, Any]:
        """过滤计划，只包含可用的工具"""
        if "steps" not in plan:
            return plan

        filtered_steps = []
        for step in plan["steps"]:
            filtered_step = step.copy()

            if "tools" in step:
                filtered_tools = [
                    tool for tool in step["tools"]
                    if tool in available_tools
                ]
                filtered_step["tools"] = filtered_tools

            # 如果过滤后没有工具，保留步骤但标记为无工具
            if "tools" not in filtered_step or not filtered_step["tools"]:
                filtered_step["tools"] = []

            filtered_steps.append(filtered_step)

        plan["steps"] = filtered_steps
        return plan


class TaskDecomposer:
    """任务分解器"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime

    def decompose_task(
        self,
        task: str,
        max_steps: int = 5
    ) -> List[Dict[str, Any]]:
        """分解任务为多个步骤"""
        try:
            # 这里应该是调用 LLM 进行任务分解
            # 模拟分解
            return [
                {
                    "step_id": i + 1,
                    "action": "execute",
                    "description": f"Execute step {i + 1} of the task",
                    "tools": ["bash"]
                }
                for i in range(max_steps)
            ]
        except Exception as e:
            logger.error(f"❌ Task decomposition failed: {e}")
            return []

    def extract_action_from_step(self, step: Dict[str, Any]) -> str:
        """从步骤中提取动作"""
        return step.get("action", "execute").lower()

    def extract_tools_from_step(self, step: Dict[str, Any]) -> List[str]:
        """从步骤中提取工具列表"""
        return step.get("tools", [])


class PlanExecutor:
    """计划执行器"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime
        self.planner = Planner(runtime)
        self.decomposer = TaskDecomposer(runtime)

    async def execute_plan(
        self,
        plan: Dict[str, Any]
    ) -> List[Message]:
        """执行计划"""
        logger.info(f"🎯 Executing plan: {len(plan.get('steps', []))} steps")

        messages = []
        steps = plan.get("steps", [])

        for i, step in enumerate(steps):
            logger.info(f"🎯 Step {i + 1}/{len(steps)}: {step.get('description', '')}")

            # 获取可用工具
            available_tools = self._get_available_tools()
            filtered_step = self.planner.filter_plan_by_tools(step, available_tools)

            # 根据动作类型执行
            action = self.decomposer.extract_action_from_step(filtered_step)
            tools = self.decomposer.extract_tools_from_step(filtered_step)

            if action == "analyze":
                messages.extend(await self._execute_analysis_step(filtered_step))
            elif action == "execute":
                messages.extend(await self._execute_action_step(filtered_step, tools))
            elif action == "verify":
                messages.extend(await self._execute_verification_step(filtered_step))
            elif action == "refine":
                messages.extend(await self._execute_refinement_step(filtered_step))

            # 验证计划完整性
            if not self.planner.validate_plan(filtered_step):
                logger.warning(f"⚠️  Step {i + 1} validation warnings")

        return messages

    async def _execute_analysis_step(
        self,
        step: Dict[str, Any]
    ) -> List[Message]:
        """执行分析步骤"""
        logger.debug(f"📊 Executing analysis step: {step.get('description', '')}")
        await asyncio.sleep(0.1)

        return [
            AssistantMessage(
                content=f"✅ Analysis step completed: {step.get('description', '')}",
                metadata={"step_type": "analysis"}
            )
        ]

    async def _execute_action_step(
        self,
        step: Dict[str, Any],
        tools: List[str]
    ) -> List[Message]:
        """执行动作步骤"""
        logger.debug(f"🔧 Executing action step with tools: {tools}")

        # 这里应该执行实际的工具调用
        await asyncio.sleep(0.2)

        return [
            AssistantMessage(
                content=f"✅ Action step completed: {step.get('description', '')}",
                metadata={"step_type": "action", "tools": tools}
            )
        ]

    async def _execute_verification_step(
        self,
        step: Dict[str, Any]
    ) -> List[Message]:
        """执行验证步骤"""
        logger.debug(f"🔍 Executing verification step: {step.get('description', '')}")
        await asyncio.sleep(0.1)

        return [
            AssistantMessage(
                content=f"✅ Verification step completed: {step.get('description', '')}",
                metadata={"step_type": "verification"}
            )
        ]

    async def _execute_refinement_step(
        self,
        step: Dict[str, Any]
    ) -> List[Message]:
        """执行细化步骤"""
        logger.debug(f"🎨 Executing refinement step: {step.get('description', '')}")
        await asyncio.sleep(0.1)

        return [
            AssistantMessage(
                content=f"✅ Refinement step completed: {step.get('description', '')}",
                metadata={"step_type": "refinement"}
            )
        ]

    def _get_available_tools(self) -> List[str]:
        """获取可用工具列表"""
        if self.runtime.tools:
            return [tool.name for tool in self.runtime.tools]
        return []


import asyncio
