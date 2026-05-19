"""
测试 core 模块 —— AgentState
"""
import time
from src.claude_code_agent.core.state import AgentState, AgentStatus


class TestAgentStatus:
    def test_values(self):
        assert AgentStatus.INITIALIZED.value == "initialized"
        assert AgentStatus.RUNNING.value == "running"
        assert AgentStatus.COMPLETED.value == "completed"
        assert AgentStatus.FAILED.value == "failed"
        assert AgentStatus.PAUSED.value == "paused"
        assert AgentStatus.STOPPED.value == "stopped"


class TestAgentState:
    def test_init_defaults(self):
        state = AgentState()
        assert state.status == AgentStatus.INITIALIZED
        assert state.iteration == 0
        assert state.max_iterations == 10
        assert state.tool_calls == 0
        assert state.tool_results == 0
        assert state.progress_percentage == 0.0
        assert state.error is None

    def test_agent_id_is_unique(self):
        s1 = AgentState()
        s2 = AgentState()
        assert s1.agent_id != s2.agent_id

    def test_start(self):
        state = AgentState()
        state.start()
        assert state.status == AgentStatus.RUNNING
        assert state.start_time is not None

    def test_complete(self):
        state = AgentState()
        state.start()
        state.complete()
        assert state.status == AgentStatus.COMPLETED
        assert state.end_time is not None
        assert state.elapsed_seconds > 0

    def test_fail(self):
        state = AgentState()
        state.start()
        state.fail("something broke", error_type="ValueError")
        assert state.status == AgentStatus.FAILED
        assert state.error == "something broke"
        assert state.error_type == "ValueError"

    def test_stop(self):
        state = AgentState()
        state.start()
        state.stop()
        assert state.status == AgentStatus.STOPPED
        assert state.end_time is not None

    def test_pause_and_resume(self):
        state = AgentState()
        state.start()
        state.pause()
        assert state.status == AgentStatus.PAUSED
        state.resume()
        assert state.status == AgentStatus.RUNNING

    def test_pause_not_running(self):
        state = AgentState()
        state.pause()  # 未运行，不应改变状态
        assert state.status == AgentStatus.INITIALIZED

    def test_resume_not_paused(self):
        state = AgentState()
        state.status = AgentStatus.COMPLETED
        state.resume()  # 已完成，不应改变
        assert state.status == AgentStatus.COMPLETED

    def test_set_message(self):
        state = AgentState()
        state.set_message("working...")
        assert state.current_message == "working..."

    def test_add_message(self):
        state = AgentState()
        state.add_message("step1 done")
        state.add_message("step2 done")
        assert len(state.messages) == 2
        assert state.messages[0] == "step1 done"

    def test_increment_step(self):
        state = AgentState()
        state.total_steps = 5
        state.increment_step()
        assert state.current_step == 1
        assert state.progress_percentage == 20.0
        state.increment_step()
        assert state.current_step == 2

    def test_get_progress(self):
        state = AgentState()
        state.start()
        state.total_steps = 10
        state.increment_step()
        progress = state.get_progress()
        assert progress["agent_id"] == state.agent_id
        assert progress["status"] == "running"
        assert progress["current_step"] == 1
        assert progress["total_steps"] == 10

    def test_to_dict(self):
        state = AgentState()
        state.user_prompt = "hello"
        d = state.to_dict()
        assert d["agent_id"] == state.agent_id
        assert d["user_prompt"] == "hello"
        assert d["status"] == "initialized"

    def test_from_dict(self):
        data = {
            "agent_id": "test_agent",
            "status": "running",
            "iteration": 3,
            "max_iterations": 5,
            "user_prompt": "test",
            "tool_calls": 2,
        }
        state = AgentState.from_dict(data)
        assert state.agent_id == "test_agent"
        assert state.status == AgentStatus.RUNNING
        assert state.iteration == 3
        assert state.max_iterations == 5

    def test_get_duration_before_start(self):
        state = AgentState()
        duration = state.get_duration()
        assert duration == 0.0

    def test_get_duration_after_start(self):
        state = AgentState()
        state.start()
        state.complete()
        duration = state.get_duration()
        assert duration > 0.0

    def test_from_dict_with_string_status(self):
        state = AgentState(status="paused")
        assert state.status == AgentStatus.PAUSED

    def test_from_dict_with_invalid_status(self):
        state = AgentState(status="invalid_status")
        assert state.status == AgentStatus.INITIALIZED
