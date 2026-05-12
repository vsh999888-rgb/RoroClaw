"""
core/common.py
Common utilities and data structures used across the codebase
"""
import re
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional


@dataclass
class ToolCall:
    """Represents a tool call from a skill"""
    tool_name: str
    params: Dict[str, Any] = field(default_factory=dict)


def make_serializable(obj: Any) -> Any:
    """
    Recursively convert an object to JSON-serializable format.
    Handles dataclasses, enums, and other non-serializable types.
    """
    from enum import Enum
    from pathlib import Path
    
    if isinstance(obj, dict):
        return {k: make_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [make_serializable(item) for item in obj]
    elif isinstance(obj, Enum):
        return obj.value
    elif isinstance(obj, Path):
        return str(obj)
    elif hasattr(obj, '__dict__'):
        return make_serializable(obj.__dict__)
    elif hasattr(obj, '__dataclass_fields__'):
        return make_serializable(asdict(obj))
    else:
        return obj


def extract_error_type(error_msg: str) -> str:
    """Extract error type from error message"""
    if not error_msg:
        return ""
    
    error_types = [
        "AssertionError", "TypeError", "ImportError", 
        "SyntaxError", "NameError", "ModuleNotFoundError",
        "ValueError", "KeyError", "IndexError", "AttributeError"
    ]
    
    for error_type in error_types:
        if error_type in error_msg:
            return error_type
    
    return "UnknownError"


def extract_path_from_task(task: str) -> Optional[str]:
    """
    Extract file path from task text.
    Supports .py/.txt/.md/.json/.yaml/.yml/.toml/.ini/.cfg extensions.
    Doesn't misidentify common English words as paths.
    """
    task_lower = task.lower()
    
    # Common words that should NOT be treated as paths
    common_words = {
        "files", "file", "directory", "folder", "workspace",
        "project", "code", "script", "module", "function",
        "class", "method", "test", "tests", "src", "source",
        "readme", "license", "config", "setup", "build",
        "hello", "world", "foo", "bar", "baz"
    }
    
    # Valid file extensions
    valid_extensions = {
        '.py', '.txt', '.md', '.json', '.yaml', '.yml', 
        '.toml', '.ini', '.cfg', '.js', '.ts', '.jsx', '.tsx',
        '.html', '.css', '.sh', '.bat', '.cmd', '.ps1'
    }
    
    # Try to find quoted paths first
    quoted_pattern = r'["\']([^"\']+\.\w+)["\']'
    match = re.search(quoted_pattern, task)
    if match:
        path = match.group(1)
        # Check if it has a valid extension
        _, ext = path.rsplit('.', 1) if '.' in path else ('', '')
        if f'.{ext}' in valid_extensions:
            return path
    
    # Try to find paths with slashes
    slash_pattern = r'([\w./-]+\.\w+)'
    matches = re.findall(slash_pattern, task)
    for match in matches:
        if '/' in match or '\\' in match:
            _, ext = match.rsplit('.', 1) if '.' in match else ('', '')
            if f'.{ext}' in valid_extensions:
                return match
    
    # Try to find standalone filenames with valid extensions
    word_pattern = r'\b(\w+\.\w+)\b'
    matches = re.findall(word_pattern, task)
    for match in matches:
        word_part = match.split('.')[0].lower()
        _, ext = match.rsplit('.', 1)
        
        # Skip common words
        if word_part in common_words:
            continue
        
        # Check if it has a valid extension
        if f'.{ext}' in valid_extensions:
            return match
    
    return None


def extract_pattern_from_task(task: str) -> Optional[str]:
    """Extract search pattern from task"""
    # Try quoted strings first
    quoted_pattern = r'["\']([^"\']+)["\']'
    match = re.search(quoted_pattern, task)
    if match:
        return match.group(1)
    
    return None


def extract_content_from_task(task: str) -> Optional[str]:
    """Extract content to write from task"""
    # Try to find content after keywords like "write", "create", "save"
    write_keywords = ["write", "create", "save", "add"]
    task_lower = task.lower()
    
    for keyword in write_keywords:
        if keyword in task_lower:
            # Try to find quoted content
            quoted_pattern = r'["\']([^"\']+)["\']'
            matches = re.findall(quoted_pattern, task)
            if matches:
                # Return the last quoted string (likely the content)
                return matches[-1]
    
    return None


def extract_command_from_task(task: str) -> Optional[str]:
    """Extract command from task"""
    # Try to find command after keywords like "run", "execute", "command"
    command_keywords = ["run", "execute", "command", "bash", "shell"]
    task_lower = task.lower()
    
    for keyword in command_keywords:
        if keyword in task_lower:
            # Try to find quoted command
            quoted_pattern = r'["\']([^"\']+)["\']'
            match = re.search(quoted_pattern, task)
            if match:
                return match.group(1)
    
    return None
