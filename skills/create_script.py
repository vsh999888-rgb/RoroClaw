"""
skills/create_script.py
创建脚本的 Skill

匹配：含有 "create" / "write" / "创建" 的任务
输出：ToolCall("write", {"path": ..., "content": ...})
"""
from typing import Dict, Any, Optional
from pathlib import Path
from .base import BaseSkill, SkillResult, ToolCall


class CreateScriptSkill(BaseSkill):
    """创建脚本的 Skill"""

    NAME = "create_script"

    TRIGGER_WORDS = [
        "create", "write new", "新建", "创建",
        "generate", "生成"
    ]

    DEFAULT_TEMPLATE = '''
"""
{name}
"""


def {func_name}():
    """{name}"""
    print("{name}")


if __name__ == "__main__":
    {func_name}()
'''.strip()

    def match(self, task: str) -> float:
        """返回匹配置信度 [0, 1]"""
        task_lower = task.lower()
        has_trigger = any(w in task_lower for w in self.TRIGGER_WORDS)
        has_path = bool(self._extract_path(task))

        if has_trigger and has_path:
            return 0.80
        if has_trigger:
            return 0.70
        return 0.0

    def plan(self, task: str, context: Dict[str, Any]) -> SkillResult:
        """分析任务，生成 write ToolCall"""
        path = context.get("path") or self._extract_path(task)
        content = context.get("content", "")

        if not path:
            return SkillResult(
                success=False,
                tool_calls=[],
                error="无法从任务中提取文件路径",
                fallback_hint="deepseek_generate"
            )

        if not content:
            content = self._extract_content_from_task(task)

        if not content:
            name = Path(path).stem.replace("_", " ").title()
            func_name = name.replace(" ", "_").lower()
            content = self.DEFAULT_TEMPLATE.format(
                name=name,
                func_name=func_name
            )

        return SkillResult(
            success=True,
            tool_calls=[ToolCall("write", {"path": path, "content": content})],
        )

    def _extract_path(self, task: str) -> Optional[str]:
        """
        Extract file path from task text for create/write operations.

        Rules:
        - Must contain '.' (extension) or '/' (directory separator)
        - Supports: src/greet.py, output.txt, test.py, etc.
        """
        words = task.split()
        for word in words:
            word = word.strip('",\'()[]{}')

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

    def _extract_content_from_task(self, task: str) -> str:
        import re

        m = re.search(r'(?:that|which)\s+prints?\s+["\']?([^"\']+?)["\']?\s*$', task, re.IGNORECASE)
        if m:
            text = m.group(1).strip().strip("\"'")
            return f'print("{text}")\n'

        m = re.search(r'with\s+the\s+text\s+["\']?([^"\']+?)["\']?\s*$', task, re.IGNORECASE)
        if m:
            return m.group(1).strip() + '\n'

        m = re.search(r'containing\s+(.+)', task, re.IGNORECASE)
        if m:
            return m.group(1).strip() + '\n'

        return ''
