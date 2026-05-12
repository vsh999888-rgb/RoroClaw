#!/usr/bin/env python3
"""
skills/base.py
所有 Skill 的基类

关键特性：SkillResult.can_execute 属性防止静默成功 Bug！
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod

# Import ToolCall from core.common to avoid duplication
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from core.common import ToolCall


@dataclass
class SkillResult:
    """
    Skill.plan() 的返回结果 - 表示意图，而非执行！

    关键：can_execute 属性仅在以下条件都满足时返回 True：
    - success == True AND
    - len(tool_calls) > 0

    这可以防止静默成功 Bug，即工具调用为空的 skill 被错误地视为成功执行。
    """

    success: bool = False
    tool_calls: List[ToolCall] = field(default_factory=list)
    error: str = ""
    fallback_hint: str = ""  # Suggestion for what to try next

    @property
    def can_execute(self) -> bool:
        """
        检查此结果是否有可执行的工具调用。

        仅当以下两个条件都满足时返回 True：
        1. success 为 True
        2. 至少有一个 tool_call 要执行

        这是静默成功 Bug 的修复！
        """
        return self.success and len(self.tool_calls) > 0


class BaseSkill(ABC):
    """所有 Skill 的抽象基类"""

    @abstractmethod
    def match(self, task: str) -> float:
        """
        Determine how well this skill matches the task.

        Returns confidence score between 0.0 and 1.0.
        Higher score = better match.

        Example:
            ReadFileSkill.match("Read test.txt") -> 0.95
            ReadFileSkill.match("Create new file") -> 0.1
        """
        pass

    @abstractmethod
    def plan(self, task: str, context: Dict[str, Any]) -> SkillResult:
        """
        Plan the skill's actions based on task and context.

        IMPORTANT: This method only generates ToolCalls (INTENT).
        It does NOT execute anything directly!

        The executor will run these ToolCalls and return real results.

        Args:
            task: The user's task description
            context: Additional context including:
                - error_log: Previous error (if any)
                - history: Execution history
                - task: Original task string

        Returns:
            SkillResult with tool_calls to execute.
            If cannot plan, return SkillResult(success=False, error=...)
        """
        pass

    def __repr__(self):
        return f"{self.__class__.__name__}()"
