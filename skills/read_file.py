"""
skills/read_file.py
读取文件的 Skill

匹配：含有 "read" / "show" / "open" + 文件路径的任务
输出：ToolCall("read", {"path": ...})
"""
import re
from typing import Dict, Any, Optional
from .base import BaseSkill, SkillResult, ToolCall


class ReadFileSkill(BaseSkill):
    """读取文件的 Skill - 遵循统一接口"""

    NAME = "read_file"

    TRIGGER_WORDS = [
        "read", "show", "open", "display", "print", "view",
        "查看", "读取", "打开"
    ]

    # Common words that should NOT be treated as file paths
    COMMON_WORDS = {
        "files", "file", "the", "a", "an", "is", "are", "was", "were",
        "in", "on", "at", "to", "for", "of", "with", "by", "from",
    }

    WRITE_KEYWORDS = {
        "write", "create", "新建", "创建", "生成", "generate",
        "fix", "repair", "refactor", "debug", "modify", "update",
        "implement", "add type", "add docstring", "optimize",
    }

    def match(self, task: str) -> float:
        """
        返回匹配置信度 [0, 1]
        > 0.6 才会被选中
        
        修复：只有明确"读"意图时才高分，避免 fix/refactor 任务被误匹配
        """
        task_lower = task.lower()
        
        # Don't match if task is clearly a write/create/fix operation
        if any(w in task_lower for w in self.WRITE_KEYWORDS):
            return 0.0
        
        has_trigger = any(w in task_lower for w in self.TRIGGER_WORDS)
        has_path = bool(self._extract_path(task))

        # Only match when BOTH trigger word AND path are present
        if has_trigger and has_path:
            return 0.85
        
        # If only path exists but no read trigger, don't match
        # This prevents "Fix bug in src/utils.py" from matching read_file
        return 0.0

    def plan(self, task: str, context: Dict[str, Any]) -> SkillResult:
        """
        分析任务，生成 ToolCall 列表
        不执行任何 IO
        """
        path = context.get("path") or self._extract_path(task)

        if not path:
            return SkillResult(
                success=False,
                tool_calls=[],
                error="无法从任务中提取文件路径",
                fallback_hint="deepseek_explain"
            )

        return SkillResult(
            success=True,
            tool_calls=[ToolCall("read", {"path": path})],
        )

    def _extract_path(self, task: str) -> Optional[str]:
        """
        Extract file path from task text.

        Rules:
        - Must contain '.' (extension) or '/' (directory separator)
        - Must not be a common English word
        - Supports: test.txt, README.md, src/utils.py, etc.
        """
        words = task.split()
        for word in words:
            word = word.strip('",\'()[]{}')

            # Skip common words
            if word.lower() in self.COMMON_WORDS:
                continue

            # Check for file extension pattern (.py, .txt, .md, etc.)
            if ('.' in word and any(word.endswith(ext) for ext in [
                '.py', '.txt', '.md', '.json', '.yaml', '.yml',
                '.toml', '.ini', '.cfg', '.html', '.css', '.js'
            ])):
                return word

            # Check for directory separator (relative/absolute paths)
            if '/' in word or '\\' in word:
                if not word.startswith('http') and not word.startswith('www'):
                    return word

        return None
