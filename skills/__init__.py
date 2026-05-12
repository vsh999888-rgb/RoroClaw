"""
Skills Module - 确定性任务模板

所有 Skill 继承自 base.BaseSkill，遵循统一接口：
- match(task) -> confidence [0, 1]
- plan(task, context) -> SkillResult (包含 ToolCall 列表)
"""
from .base import BaseSkill, SkillResult
from core.common import ToolCall
from .read_file import ReadFileSkill
from .list_files import ListFilesSkill
from .grep_pattern import GrepPatternSkill
from .run_pytest import RunPytestSkill
from .create_script import CreateScriptSkill

__all__ = [
    "BaseSkill",
    "ToolCall",
    "SkillResult",
    "ReadFileSkill",
    "ListFilesSkill",
    "GrepPatternSkill",
    "RunPytestSkill",
    "CreateScriptSkill"
]
