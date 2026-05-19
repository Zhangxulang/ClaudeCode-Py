"""Agent 反射系统实现"""
import asyncio
from typing import Any, Dict, List, Optional, Callable
from loguru import logger

from ..models.message import Message, AssistantMessage
from .runtime import AgentConfig, AgentContext


class Reflection:
    """Agent 反射系统"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime
        self.context = runtime.context
        self.config = runtime.config

        # 钩子
        self.before_reflection_hooks: List[Callable] = []
        self.after_reflection_hooks: List[Callable] = []

    def add_before_reflection_hook(self, hook: Callable) -> None:
        """添加反射前钩子"""
        self.before_reflection_hooks.append(hook)
        logger.debug(f"➕ Added before-reflection hook: {hook.__name__}")

    def add_after_reflection_hook(self, hook: Callable) -> None:
        """添加反射后钩子"""
        self.after_reflection_hooks.append(hook)
        logger.debug(f"➕ Added after-reflection hook: {hook.__name__}")

    async def reflect(self) -> Dict[str, Any]:
        """执行反射分析"""
        logger.info(f"🪞 Reflecting on execution: {self.config.name}")

        try:
            # 运行反射前钩子
            await self._run_before_reflection_hooks()

            # 获取执行历史
            execution_history = self._get_execution_history()

            # 分析执行质量
            analysis = await self._analyze_execution(execution_history)

            # 生成反思
            reflection = await self._generate_reflection(analysis)

            # 运行反射后钩子
            await self._run_after_reflection_hooks(reflection)

            logger.info(f"✅ Reflection completed")
            return reflection

        except Exception as e:
            logger.error(f"❌ Reflection failed: {e}")
            return {"issues": ["Reflection failed"]}

    def _get_execution_history(self) -> List[Dict[str, Any]]:
        """获取执行历史"""
        history = []

        for i, msg in enumerate(self.context.messages):
            if isinstance(msg, AssistantMessage):
                content = msg.content if isinstance(msg.content, str) else ""
                history.append({
                    "index": i,
                    "type": "assistant",
                    "content": content[:500]  # 限制长度
                })

        return history

    async def _analyze_execution(
        self,
        history: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """分析执行质量"""
        try:
            # 调用 LLM 分析执行
            await asyncio.sleep(0.2)

            # 模拟分析结果
            return {
                "tool_usage_score": 0.8,
                "clarity_score": 0.9,
                "correctness_score": 0.85,
                "tool_efficiency": 0.75,
                "reasoning_depth": 0.9
            }

        except Exception as e:
            logger.error(f"❌ Failed to analyze execution: {e}")
            return {}

    async def _generate_reflection(
        self,
        analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """生成反思内容"""
        try:
            # 调用 LLM 生成反思
            await asyncio.sleep(0.2)

            # 构建反思内容
            reflection = {
                "summary": "Execution was generally successful",
                "strengths": [
                    "Good tool usage",
                    "Clear reasoning"
                ],
                "areas_for_improvement": [
                    "Could use more tools for better results",
                    "Consider alternative approaches"
                ],
                "tool_recommendations": [
                    "Use bash for more complex operations",
                    "Consider file_read for code analysis"
                ],
                "next_step_suggestions": [
                    "Analyze the output more carefully",
                    "Verify all tool results"
                ]
            }

            return reflection

        except Exception as e:
            logger.error(f"❌ Failed to generate reflection: {e}")
            return {
                "summary": "Reflection generation failed",
                "issues": ["Failed to analyze execution"]
            }

    async def _run_before_reflection_hooks(self) -> None:
        """运行反射前钩子"""
        for hook in self.before_reflection_hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(self.context)
                else:
                    hook(self.context)
            except Exception as e:
                logger.error(f"❌ Before-reflection hook error: {e}")

    async def _run_after_reflection_hooks(self, reflection: Dict[str, Any]) -> None:
        """运行反射后钩子"""
        for hook in self.after_reflection_hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(reflection, self.context)
                else:
                    hook(reflection, self.context)
            except Exception as e:
                logger.error(f"❌ After-reflection hook error: {e}")


class QualityEvaluator:
    """质量评估器"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime

    def evaluate_execution(
        self,
        messages: List[Message],
        context: AgentContext
    ) -> Dict[str, float]:
        """评估执行质量"""
        scores = {
            "message_clarity": 0.0,
            "tool_effectiveness": 0.0,
            "reasoning_quality": 0.0,
            "result_correctness": 0.0,
            "efficiency": 0.0
        }

        # 评估消息清晰度
        scores["message_clarity"] = self._evaluate_message_clarity(messages)

        # 评估工具有效性
        scores["tool_effectiveness"] = self._evaluate_tool_effectiveness(context)

        # 评估推理质量
        scores["reasoning_quality"] = self._evaluate_reasoning_quality(messages)

        # 评估结果正确性
        scores["result_correctness"] = self._evaluate_result_correctness(context)

        # 评估效率
        scores["efficiency"] = self._evaluate_efficiency(context)

        return scores

    def _evaluate_message_clarity(self, messages: List[Message]) -> float:
        """评估消息清晰度"""
        # 简单评分：消息数量
        return min(1.0, len(messages) * 0.1)

    def _evaluate_tool_effectiveness(self, context: AgentContext) -> float:
        """评估工具有效性"""
        # 简单评分：工具调用数量
        tool_calls = len(context.tool_calls)
        return min(1.0, tool_calls * 0.2)

    def _evaluate_reasoning_quality(self, messages: List[Message]) -> float:
        """评估推理质量"""
        # 简单评分：基于消息中的推理标记
        reasoning_score = 0.0
        for msg in messages:
            if isinstance(msg, AssistantMessage):
                content = msg.content if isinstance(msg.content, str) else ""
                if any(word in content.lower() for word in ["therefore", "therefore", "consequently", "thus"]):
                    reasoning_score += 0.1
        return min(1.0, reasoning_score)

    def _evaluate_result_correctness(self, context: AgentContext) -> float:
        """评估结果正确性"""
        # 简单评分：成功的结果
        success_count = 0
        for result in context.messages:
            if isinstance(result, AssistantMessage):
                content = result.content if isinstance(result.content, str) else ""
                if "✅" in content:
                    success_count += 1
        return min(1.0, success_count * 0.2)

    def _evaluate_efficiency(self, context: AgentContext) -> float:
        """评估效率"""
        # 简单评分：执行时间
        duration = context.get_duration_seconds()
        # 假设 60 秒为满分
        return max(0.0, min(1.0, 60.0 / (duration + 1)))


class AdaptiveStrategy:
    """自适应策略"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime
        self.evaluator = QualityEvaluator(runtime)

    def determine_next_strategy(
        self,
        quality_scores: Dict[str, float]
    ) -> Dict[str, Any]:
        """确定下一个策略"""
        strategy = {
            "type": "continue",
            "confidence": 0.5,
            "reason": "Quality scores are acceptable",
            "parameters": {}
        }

        # 根据质量分数调整策略
        avg_score = sum(quality_scores.values()) / len(quality_scores)

        if avg_score >= 0.8:
            strategy["type"] = "continue_optimized"
            strategy["reason"] = "High quality execution"
            strategy["parameters"]["max_iterations"] = 5
        elif avg_score >= 0.6:
            strategy["type"] = "continue"
            strategy["reason"] = "Acceptable quality, continuing"
        else:
            strategy["type"] = "refine"
            strategy["reason"] = "Quality below threshold, need refinement"
            strategy["parameters"]["focus_area"] = "improve_tool_usage"

        return strategy

    def adjust_tool_usage(
        self,
        quality_scores: Dict[str, float],
        context: AgentContext
    ) -> List[str]:
        """调整工具使用策略"""
        if quality_scores.get("tool_effectiveness", 0) < 0.5:
            return [
                "Use more tools for better results",
                "Consider bash for complex operations",
                "Add file_read for code analysis"
            ]
        elif quality_scores.get("reasoning_quality", 0) < 0.5:
            return [
                "Improve reasoning in responses",
                "Add more detailed explanations",
                "Use reasoning markers (therefore, thus)"
            ]
        else:
            return ["Current tool usage is effective"]


class ReflectionLogger:
    """反射日志记录器"""

    def __init__(self, runtime: 'AgentRuntime'):
        self.runtime = runtime

    def log_reflection(
        self,
        reflection: Dict[str, Any],
        quality_scores: Dict[str, float]
    ) -> None:
        """记录反射结果"""
        log_entry = {
            "timestamp": asyncio.get_event_loop().time(),
            "agent_id": self.runtime.context.agent_id,
            "quality_scores": quality_scores,
            "reflection": reflection,
            "iteration": self.runtime.context.current_step
        }

        logger.info(f"📝 Reflection log: {log_entry}")

        # 这里可以添加持久化逻辑
        # await self._persist_log(log_entry)

    def generate_summary_report(
        self,
        reflections: List[Dict[str, Any]],
        quality_scores: List[Dict[str, float]]
    ) -> str:
        """生成总结报告"""
        if not reflections:
            return "No reflection data available"

        # 计算平均质量分数
        avg_scores = {
            key: sum(scores.get(key, 0) for scores in quality_scores) / len(quality_scores)
            for key in quality_scores[0].keys()
        }

        # 构建报告
        report = f"""# Agent Execution Report

## Summary
- Total Iterations: {len(reflections)}
- Average Quality Scores:
  - Message Clarity: {avg_scores.get('message_clarity', 0):.2f}
  - Tool Effectiveness: {avg_scores.get('tool_effectiveness', 0):.2f}
  - Reasoning Quality: {avg_scores.get('reasoning_quality', 0):.2f}
  - Result Correctness: {avg_scores.get('result_correctness', 0):.2f}
  - Efficiency: {avg_scores.get('efficiency', 0):.2f}

## Key Insights
"""

        for i, (reflection, scores) in enumerate(zip(reflections, quality_scores), 1):
            report += f"\n### Iteration {i}\n"
            report += f"- Quality Score: {sum(scores.values()) / len(scores):.2f}\n"
            if "summary" in reflection:
                report += f"- Summary: {reflection['summary']}\n"
            if "areas_for_improvement" in reflection:
                report += f"- Areas to Improve: {', '.join(reflection['areas_for_improvement'])}\n"

        return report


import asyncio
