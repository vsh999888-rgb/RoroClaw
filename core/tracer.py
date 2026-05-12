"""
Core Tracer Module - 18维度追踪指标
"""
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

from .common import make_serializable


@dataclass
class TraceStep:
    """追踪步骤"""
    step_id: int
    timestamp: str
    tool_name: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    execution_status: str = "pending"
    outcome_status: str = "pending"
    return_to_planner: bool = False
    error: str = ""
    output: str = ""
    duration_ms: float = 0.0
    deepseek_called: bool = False
    deepseek_tokens: int = 0
    safety_checked: bool = False
    safety_violations: List[Dict[str, Any]] = field(default_factory=list)
    skill_name: Optional[str] = None
    skill_self_success: bool = False
    planner_mode: str = "unknown"
    routing_decision: str = ""


@dataclass
class SessionTrace:
    """会话追踪"""
    session_id: str
    start_time: str
    task: str = ""
    planner_mode: str = "hybrid"
    end_time: Optional[str] = None
    success: bool = False
    total_duration_ms: float = 0.0
    total_deepseek_calls: int = 0
    total_deepseek_tokens: int = 0
    safety_blocks: int = 0
    skill_hits: int = 0
    skill_misses: int = 0
    steps: List[TraceStep] = field(default_factory=list)


class Tracer:
    """追踪器 - 18维度指标"""

    def __init__(self, trace_dir: str = "./data/traces"):
        self.base_trace_dir = Path(trace_dir)
        self.base_trace_dir.mkdir(parents=True, exist_ok=True)
        
        self.trace_dir = self.base_trace_dir
        self.current_trace: Optional[SessionTrace] = None
        self.current_step_id: int = 0

    def start_session(self, task: str, planner_mode: str = "hybrid", session_id: str = "") -> str:
        """开始会话追踪"""
        if not session_id:
            session_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{id(self)}"
        
        run_id = f"{planner_mode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.trace_dir = self.base_trace_dir / run_id
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        
        self.current_trace = SessionTrace(
            session_id=session_id,
            start_time=datetime.now().isoformat(),
            task=task,
            planner_mode=planner_mode
        )
        self.current_step_id = 0
        return session_id

    def end_session(self, success: bool):
        """结束会话追踪"""
        if not self.current_trace:
            return

        self.current_trace.end_time = datetime.now().isoformat()
        self.current_trace.success = success

        start = datetime.fromisoformat(self.current_trace.start_time)
        end = datetime.fromisoformat(self.current_trace.end_time)
        self.current_trace.total_duration_ms = (end - start).total_seconds() * 1000

        self.current_trace.total_deepseek_calls = sum(1 for step in self.current_trace.steps if step.deepseek_called)
        self.current_trace.total_deepseek_tokens = sum(step.deepseek_tokens for step in self.current_trace.steps)

        self.current_trace.safety_blocks = sum(1 for step in self.current_trace.steps if step.execution_status == "blocked")

        self.current_trace.skill_hits = sum(1 for step in self.current_trace.steps if step.skill_name)
        self.current_trace.skill_misses = len([s for s in self.current_trace.steps if not s.skill_name and s.tool_name not in ["final", "blocked"]])

        self._save_trace()

    def record_step(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        execution_status: str = "success",
        outcome_status: str = "pending",
        return_to_planner: bool = False,
        error: str = "",
        output: str = "",
        duration_ms: float = 0.0,
        deepseek_called: bool = False,
        deepseek_tokens: int = 0,
        safety_checked: bool = False,
        safety_violations: List[Dict[str, Any]] = None,
        skill_name: Optional[str] = None,
        skill_self_success: bool = False,
        planner_mode: str = "unknown",
        routing_decision: str = ""
    ) -> int:
        """记录一个执行步骤"""
        if not self.current_trace:
            return -1

        self.current_step_id += 1

        step = TraceStep(
            step_id=self.current_step_id,
            timestamp=datetime.now().isoformat(),
            tool_name=tool_name,
            parameters=parameters,
            execution_status=execution_status,
            outcome_status=outcome_status,
            return_to_planner=return_to_planner,
            error=error,
            output=output,
            duration_ms=duration_ms,
            deepseek_called=deepseek_called,
            deepseek_tokens=deepseek_tokens,
            safety_checked=safety_checked,
            safety_violations=safety_violations or [],
            skill_name=skill_name,
            skill_self_success=skill_self_success,
            planner_mode=planner_mode,
            routing_decision=routing_decision
        )

        self.current_trace.steps.append(step)
        return self.current_step_id

    def update_step_outcome(
        self,
        step_id: int,
        outcome_status: str,
        success: bool
    ):
        """更新步骤结果"""
        if not self.current_trace:
            return

        for step in self.current_trace.steps:
            if step.step_id == step_id:
                step.outcome_status = outcome_status
                break

    def get_latest_trace(self) -> Dict[str, Any]:
        """获取最新trace"""
        if not self.current_trace:
            return {}
        return asdict(self.current_trace)

    def get_metrics(self) -> Dict[str, Any]:
        """获取指标"""
        if not self.current_trace:
            return {}

        return {
            "total_steps": len(self.current_trace.steps),
            "total_deepseek_calls": self.current_trace.total_deepseek_calls,
            "total_deepseek_tokens": self.current_trace.total_deepseek_tokens,
            "safety_blocks": self.current_trace.safety_blocks,
            "skill_hits": self.current_trace.skill_hits,
            "skill_misses": self.current_trace.skill_misses,
            "success": self.current_trace.success,
            "total_duration_ms": self.current_trace.total_duration_ms
        }

    def _make_serializable(self, obj: Any) -> Any:
        """递归转换对象为JSON可序列化格式 - 使用公共模块实现"""
        return make_serializable(obj)

    def _save_trace(self):
        """保存trace到文件"""
        if not self.current_trace:
            return

        trace_file = self.trace_dir / f"trace_{self.current_trace.session_id}.json"
        trace_dict = asdict(self.current_trace)
        trace_dict = self._make_serializable(trace_dict)
        with open(trace_file, "w", encoding="utf-8") as f:
            json.dump(trace_dict, f, indent=2, ensure_ascii=False)

    def get_all_traces(self) -> List[Dict[str, Any]]:
        """获取所有trace"""
        traces = []
        for trace_file in self.trace_dir.glob("trace_*.json"):
            with open(trace_file, "r", encoding="utf-8") as f:
                traces.append(json.load(f))
        return traces
