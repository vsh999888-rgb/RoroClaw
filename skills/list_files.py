"""
skills/list_files.py
列出目录内容 - 解决 "List files" 死循环问题

专门处理 "list files"、"show files"、"what's in X" 这类任务。
这个 skill 存在的意义：防止 rule planner 把 "files" 当路径导致死循环。
"""
import re
from typing import Dict, Any
from .base import BaseSkill, SkillResult, ToolCall


class ListFilesSkill(BaseSkill):
    """列出目录的 Skill - 防止路径误判导致的死循环"""

    NAME = "list_files"

    TRIGGER_PHRASES = [
        "list files", "list the files", "show files", "show me files",
        "what files", "what's in", "whats in", "directory contents",
        "ls ", "list dir", "列出文件", "查看目录"
    ]

    def match(self, task: str) -> float:
        """
        返回匹配置信度 [0, 1]
        专门识别"列出文件"类任务
        """
        task_lower = task.lower()

        # 精确匹配触发短语
        for phrase in self.TRIGGER_PHRASES:
            if phrase in task_lower:
                return 0.85

        # "list" 且不含文件扩展名 → 大概率是 ls（不是 read file）
        if "list" in task_lower and not re.search(r'\.\w{2,4}\b', task_lower):
            return 0.70

        return 0.0

    def plan(self, task: str, context: Dict[str, Any]) -> SkillResult:
        """
        分析任务，生成 ToolCall 列表
        默认列出当前目录 '.'
        """
        path = self._extract_dir(task)

        return SkillResult(
            success=True,
            tool_calls=[ToolCall("ls", {"path": path})],
        )

    def _extract_dir(self, task: str) -> str:
        """提取目录路径，默认 '.' """
        # src/ tests/ docs/ 等明确目录
        m = re.search(r'\b((?:src|tests?|docs?|lib|scripts?)/[^\s]*|\.)\b', task, re.IGNORECASE)
        if m:
            return m.group(1)

        # "in X/" 形式
        m = re.search(r'in\s+([a-zA-Z0-9_./]+/)', task, re.IGNORECASE)
        if m:
            return m.group(1)

        return "."
