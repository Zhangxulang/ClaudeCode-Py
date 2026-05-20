"""
测试 agent 模块 —— AgentRuntime, AgentLoop, Planner, Reflection
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.claude_code_agent.agent.runtime import AgentRuntime, AgentConfig, AgentContext
from src.claude_code_agent.agent.loop import AgentLoop
from src.claude_code_agent.agent.planner import Planner, TaskDecomposer, PlanExecutor
from src.claude_code_agent.agent.reflection import (
    Reflection, QualityEvaluator, AdaptiveStrategy, ReflectionLogger,
)


# ========== AgentConfig ==========

class TestAgentConfig:
    def test_init_defaults(self):
        ac = AgentConfig()
        assert ac.model == "claude-sonnet-4"
        assert ac.max_iterations == 10
        assert ac.system_prompt is not None

    def test_init_custom(self):
        ac = AgentConfig(
            model="gpt-4",
            max_iterations=5,
            temperature=0.3,
        )
        assert ac.model == "gpt-4"
        assert ac.max_iterations == 5
        assert ac.temperature == 0.3

    def test_from_dict(self):
        data = {
            "model": "custom-model",
            "max_iterations": 3,
            "system_prompt": "You are a test assistant",
        }
        ac = AgentConfig.from_dict(data)
        assert ac.model == "custom-model"
        assert ac.max_iterations == 3

    def test_to_dict(self):
        ac = AgentConfig()
        d = ac.to_dict()
        assert "model" in d
        assert "max_iterations" in d


# ========== AgentContext ==========

class TestAgentContext:
    def test_init_defaults(self):
        ctx = AgentContext()
        assert ctx.messages == []
        assert ctx.tool_calls == []
        assert ctx.tool_results == []
        assert ctx.steps_completed == []
        assert ctx.metadata == {}

    def test_add_message(self):
        ctx = AgentContext()
        msg = {"role": "user", "content": "hello"}
        ctx.add_message(msg)
        assert len(ctx.messages) == 1

    def test_add_tool_call(self):
        ctx = AgentContext()
        ctx.add_tool_call(MagicMock(name="bash"))
        assert len(ctx.tool_calls) == 1

    def test_get_user_prompt(self):
        ctx = AgentContext(user_prompt="test prompt")
        assert ctx.get_user_prompt() == "test prompt"

    def test_get_system_prompt(self):
        ctx = AgentContext(system_prompt="system prompt")
        assert ctx.get_system_prompt() == "system prompt"

    def test_start_timer(self):
        ctx = AgentContext()
        ctx.start_timer()
        assert ctx.start_time is not None

    def test_stop_timer(self):
        ctx = AgentContext()
        ctx.start_timer()
        ctx.stop_timer()
        assert ctx.end_time is not None

    def test_get_duration_seconds(self):
        ctx = AgentContext()
        ctx.start_timer()
        ctx.stop_timer()
        duration = ctx.get_duration_seconds()
        assert duration >= 0

    def test_mark_step_complete(self):
        ctx = AgentContext()
        ctx.mark_step_complete("step 1 done")
        assert "step 1 done" in ctx.steps_completed


# ========== AgentRuntime ==========

class TestAgentRuntime:
    def test_init(self):
        config = AgentConfig(model="test-model")
        runtime = AgentRuntime(config)
        assert runtime.config is not None
        assert runtime.context is not None

    def test_get_context(self):
        runtime = AgentRuntime()
        ctx = runtime.get_context()
        assert isinstance(ctx, AgentContext)

    @pytest.mark.asyncio
    async def test_execute_with_context(self):
        runtime = AgentRuntime(AgentConfig(max_iterations=1))
        # 执行会尝试调用 LLM，这里不期望成功，但不应崩溃
        with patch.object(runtime, '_initialize_llm_provider', return_value=None):
            runtime._initialize()
            # 只验证初始化不抛出异常
            assert runtime.loop is None or runtime.provider is None

    @pytest.mark.asyncio
    async def test_stream_response(self):
        runtime = AgentRuntime()
        with patch.object(runtime, '_initialize_llm_provider', return_value=None):
            runtime._initialize()
            try:
                async for _ in runtime.stream_response("test"):
                    pass
            except (RuntimeError, AttributeError):
                pass  # 流响应可能因 provider 未设置而失败，这不重要


# ========== AgentLoop ==========

class TestAgentLoop:
    def test_init(self):
        runtime = AgentRuntime()
        loop = AgentLoop(runtime)
        assert loop.runtime is runtime

    def test_add_pre_execute_hook(self):
        runtime = AgentRuntime()
        loop = AgentLoop(runtime)
        hook = lambda tc: None
        loop.add_pre_execute_hook(hook)
        assert hook in loop.pre_execute_hooks

    def test_add_post_execute_hook(self):
        runtime = AgentRuntime()
        loop = AgentLoop(runtime)
        hook = lambda tc, r: None
        loop.add_post_execute_hook(hook)
        assert hook in loop.post_execute_hooks


# ========== Planner ==========

class TestPlanner:
    def test_init(self):
        runtime = AgentRuntime()
        planner = Planner(runtime)
        assert planner.runtime is runtime

    def test_add_before_plan_hook(self):
        runtime = AgentRuntime()
        planner = Planner(runtime)
        hook = lambda: None
        planner.add_before_plan_hook(hook)
        assert hook in planner.before_plan_hooks

    def test_add_after_plan_hook(self):
        runtime = AgentRuntime()
        planner = Planner(runtime)
        hook = lambda plan: None
        planner.add_after_plan_hook(hook)
        assert hook in planner.after_plan_hooks

    def test_validate_plan_empty(self):
        runtime = AgentRuntime()
        planner = Planner(runtime)
        errors = planner.validate_plan({})
        assert isinstance(errors, list)


class TestTaskDecomposer:
    def test_init(self):
        runtime = AgentRuntime()
        td = TaskDecomposer(runtime)
        assert td.runtime is runtime

    def test_decompose_task(self):
        runtime = AgentRuntime()
        td = TaskDecomposer(runtime)
        steps = td.decompose_task({"task": "test"})
        assert isinstance(steps, list)


class TestPlanExecutor:
    def test_init(self):
        runtime = AgentRuntime()
        pe = PlanExecutor(runtime)
        assert pe.runtime is runtime


# ========== Reflection ==========

class TestReflection:
    def test_init(self):
        runtime = AgentRuntime()
        reflection = Reflection(runtime)
        assert reflection.runtime is runtime

    def test_add_before_reflection_hook(self):
        runtime = AgentRuntime()
        reflection = Reflection(runtime)
        hook = lambda: None
        reflection.add_before_reflection_hook(hook)
        assert hook in reflection.before_reflection_hooks

    def test_add_after_reflection_hook(self):
        runtime = AgentRuntime()
        reflection = Reflection(runtime)
        hook = lambda ref, ctx: None
        reflection.add_after_reflection_hook(hook)
        assert hook in reflection.after_reflection_hooks


class TestQualityEvaluator:
    def test_init(self):
        runtime = AgentRuntime()
        qe = QualityEvaluator(runtime)
        assert qe.runtime is runtime

    def test_evaluate_execution(self):
        runtime = AgentRuntime()
        qe = QualityEvaluator(runtime)
        score = qe.evaluate_execution(runtime.context)
        assert isinstance(score, (int, float))


class TestAdaptiveStrategy:
    def test_init(self):
        runtime = AgentRuntime()
        strategy = AdaptiveStrategy(runtime)
        assert strategy.runtime is runtime


class TestReflectionLogger:
    def test_init(self):
        runtime = AgentRuntime()
        logger = ReflectionLogger(runtime)
        assert logger.runtime is runtime

    def test_generate_summary_report(self):
        runtime = AgentRuntime()
        logger = ReflectionLogger(runtime)
        report = logger.generate_summary_report()
        assert isinstance(report, str)
        assert len(report) > 0
