"""
skills/grep_pattern.py
搜索模式的 Skill - 不再只搜 TODO

匹配：含有 "grep" / "search" / "find" / "搜索" 的任务
输出：ToolCall("grep", {"pattern": ..., "path": ...})
"""
import re
from typing import Dict, Any
from .base import BaseSkill, SkillResult, ToolCall


class GrepPatternSkill(BaseSkill):
    """搜索模式的 Skill"""

    NAME = "grep_pattern"

    TRIGGER_WORDS = [
        "grep", "search", "find", "查找", "搜索",
        "look for", "find all"
    ]

    def match(self, task: str) -> float:
        """返回匹配置信度 [0, 1]"""
        task_lower = task.lower()
        has_trigger = any(w in task_lower for w in self.TRIGGER_WORDS)

        if has_trigger:
            return 0.80

        # 包含 TODO/FIXME 关键词
        if any(kw in task for kw in ["TODO", "FIXME", "HACK"]):
            return 0.75

        return 0.0

    def plan(self, task: str, context: Dict[str, Any]) -> SkillResult:
        """分析任务，生成 grep ToolCall"""
        if re.search(r'\bfind\s+all\b.*\bfiles?\b|\ball\s+\w+\s+files?\b', task, re.IGNORECASE):
            return SkillResult(
                success=False,
                tool_calls=[],
                error="grep不适合查找文件列表，需要ls",
                fallback_hint="list_files"
            )

        pattern = self._extract_pattern(task)
        path = context.get("path", ".")

        if not pattern:
            pattern = "TODO"

        return SkillResult(
            success=True,
            tool_calls=[ToolCall("grep", {"pattern": pattern, "path": path})],
        )

    def _extract_pattern(self, task: str) -> str:
        """从任务中提取搜索模式，支持通用词汇"""
        m = re.search(r'\bword\s+["\']?(\w+)["\']?', task, re.IGNORECASE)
        if m:
            return m.group(1)
        m = re.search(r'(?:look |search )?for\s+(\w+)\s+(?:in|comments|pattern|file)', task, re.IGNORECASE)
        if m:
            return m.group(1)
        m = re.search(r'find\s+all\s+(\S+)', task, re.IGNORECASE)
        if m:
            return m.group(1).strip("'\"")
        if "TODO" in task:
            return "TODO"
        if "FIXME" in task:
            return "FIXME"
        if "print" in task.lower():
            return "print"
        if "def " in task:
            m = re.search(r'def\s+(\w+)', task)
            if m:
                return f"def {m.group(1)}"
        return ""
