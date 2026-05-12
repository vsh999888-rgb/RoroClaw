"""
skills/run_pytest.py
运行测试的 Skill

匹配：含有 "test" / "pytest" / "测试" 的任务
输出：ToolCall("bash", {"command": "python -m pytest -v ..."})
"""
from typing import Dict, Any
from .base import BaseSkill, SkillResult, ToolCall


class RunPytestSkill(BaseSkill):
    """运行测试的 Skill"""

    NAME = "run_pytest"

    TRIGGER_WORDS = [
        "test", "pytest", "测试", "run test",
        "run tests", "check tests"
    ]

    WRITE_KEYWORDS = {
        "write", "create", "新建", "创建", "生成", "generate"
    }

    def match(self, task: str) -> float:
        """返回匹配置信度 [0, 1]"""
        task_lower = task.lower()
        
        # Don't match if task is about writing/creating tests (should use create_script)
        if any(w in task_lower for w in self.WRITE_KEYWORDS):
            return 0.0
        
        has_trigger = any(w in task_lower for w in self.TRIGGER_WORDS)

        if has_trigger and "pytest" in task_lower:
            return 0.85
        if has_trigger:
            return 0.75
        return 0.0

    def plan(self, task: str, context: Dict[str, Any]) -> SkillResult:
        """分析任务，生成 pytest ToolCall"""
        test_file = context.get("test_file", "")
        command = context.get("command", "python -m pytest -v")

        if test_file:
            command = f"python -m pytest -v {test_file}"

        return SkillResult(
            success=True,
            tool_calls=[ToolCall("bash", {"command": command})],
        )
