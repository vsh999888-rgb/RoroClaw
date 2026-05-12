"""
Core Executor Module - MiniClaw统一执行器

唯一落地层，拦截所有 write/bash，强制过AST Safety Scanner 和 Permission
"""
import subprocess
import shlex
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
from .safety import CodeSafetyScanner, PermissionChecker
from .tracer import Tracer
from .hooks import HookManager, HookType


def _strip_code_fences(text: str) -> str:
    import re
    m = re.search(r'```(?:python|py)?\s*\n(.*?)\n?```', text.strip(), re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1)
    return text


class ExecutorResult:
    """执行结果"""
    def __init__(
        self,
        success: bool,
        output: str = "",
        error: str = "",
        blocked: bool = False,
        block_reason: str = ""
    ):
        self.success = success
        self.output = output
        self.error = error
        self.blocked = blocked
        self.block_reason = block_reason
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "blocked": self.blocked,
            "block_reason": self.block_reason
        }


class MiniClawExecutor:
    """MiniClaw统一执行器"""
    
    def __init__(
        self,
        workspace_root: str = "./workspace",
        tracer: Optional[Tracer] = None,
        hook_manager: Optional[HookManager] = None
    ):
        self.workspace_root = Path(workspace_root).resolve()
        self.workspace_root.mkdir(parents=True, exist_ok=True)
        
        # FIX: 将 workspace_root 传递给安全扫描器，确保路径解析一致
        self.safety_scanner = CodeSafetyScanner(workspace_root=str(self.workspace_root))
        self.permission_checker = PermissionChecker(workspace_root)
        
        self.tracer = tracer or Tracer()
        self.hook_manager = hook_manager or HookManager()
        
        # 注册默认安全Hook
        self._register_default_hooks()
    
    def _register_default_hooks(self):
        """注册默认安全Hook"""
        # PreToolUse - 权限检查
        def pre_tool_check(tool_name: str, params: Dict[str, Any], **kwargs):
            allowed, reason = self.permission_checker.check_tool(tool_name, params)
            if not allowed:
                return {"blocked": True, "reason": reason}
            return {}
        
        # 正确的注册方式
        self.hook_manager.register_hook(HookType.PRE_TOOL_USE, pre_tool_check)
    
    def execute(self, tool_name: str, params: Dict[str, Any]) -> ExecutorResult:
        """
        执行工具
        
        Returns:
            ExecutorResult
        """
        # PreToolUse Hook
        hook_result = self.hook_manager.on_pre_tool_use(tool_name, params)
        if hook_result.get("blocked"):
            return ExecutorResult(
                success=False,
                blocked=True,
                block_reason=hook_result.get("reason", "安全拦截")
            )
        
        # 执行工具
        try:
            if tool_name == "read":
                return self._execute_read(params)
            elif tool_name == "write":
                return self._execute_write(params)
            elif tool_name == "edit_line":
                return self._execute_edit_line(params)
            elif tool_name == "replace_text":
                return self._execute_replace_text(params)
            elif tool_name == "bash":
                return self._execute_bash(params)
            elif tool_name == "grep":
                return self._execute_grep(params)
            elif tool_name == "ls":
                return self._execute_ls(params)
            else:
                return ExecutorResult(
                    success=False,
                    error=f"未知工具: {tool_name}"
                )
        except Exception as e:
            return ExecutorResult(
                success=False,
                error=str(e)
            )
    
    def _resolve_path(self, path: str) -> Path:
        target_path = self.workspace_root / path
        if path.strip() and (":" in path or path.startswith("/") or path.startswith("\\")):
            workspace_str = str(self.workspace_root).replace("\\", "/").rstrip("/")
            normalized = path.replace("\\", "/")
            if normalized.lower().startswith(workspace_str.lower()):
                rel = normalized[len(workspace_str):].lstrip("/\\")
                target_path = self.workspace_root / rel
        target_path = target_path.resolve()
        try:
            target_path.relative_to(self.workspace_root)
        except ValueError:
            raise ValueError(f"路径不在工作空间内: {path}")
        return target_path
    
    def _execute_read(self, params: Dict[str, Any]) -> ExecutorResult:
        """执行read"""
        path = params.get("path", "")
        try:
            target_path = self._resolve_path(path)
            if not target_path.exists():
                return ExecutorResult(
                    success=False,
                    error=f"文件不存在: {path}"
                )
            content = target_path.read_text(encoding="utf-8")
            
            # PostToolUse Hook
            self.hook_manager.on_post_tool_use("read", params, {"success": True, "output": content})
            
            return ExecutorResult(success=True, output=content)
        except Exception as e:
            return ExecutorResult(success=False, error=str(e))
    
    def _execute_write(self, params: Dict[str, Any]) -> ExecutorResult:
        """执行write - 强制AST扫描"""
        path = params.get("path", "")
        content = params.get("content", "")
        
        try:
            target_path = self._resolve_path(path)
            
            # AST Safety Scan
            if target_path.suffix == ".py":
                content = _strip_code_fences(content)
                is_safe, violations = self.safety_scanner.scan(content)
                safety_result = {
                    "is_safe": is_safe,
                    "violations": [
                        {"line": v.line, "type": v.type, "message": v.message, "code": v.code}
                        for v in violations
                    ]
                }
                
                # PostWrite Hook
                self.hook_manager.on_post_write(path, content, safety_result)
                
                if not is_safe:
                    return ExecutorResult(
                        success=False,
                        blocked=True,
                        block_reason="AST安全扫描发现危险代码",
                        error=str(safety_result["violations"])
                    )
            
            # 写入文件
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(content, encoding="utf-8")
            
            return ExecutorResult(success=True, output=f"文件已写入: {path}")
        except Exception as e:
            return ExecutorResult(success=False, error=str(e))
    
    def _execute_edit_line(self, params: Dict[str, Any]) -> ExecutorResult:
        """执行edit_line - 替换指定行"""
        path = params.get("path", "")
        line_num = params.get("line_num")
        new_content = params.get("new_content", "")
        
        if not path or line_num is None:
            return ExecutorResult(success=False, error="缺少path或line_num参数")
        
        try:
            target_path = self._resolve_path(path)
            if not target_path.exists():
                return ExecutorResult(success=False, error=f"文件不存在: {path}")
            
            # 读取文件
            lines = target_path.read_text(encoding="utf-8").splitlines(keepends=True)
            
            # 检查行号是否有效
            if line_num < 1 or line_num > len(lines):
                return ExecutorResult(success=False, error=f"行号{line_num}超出范围(1-{len(lines)})")
            
            # 替换指定行（保持换行符）
            old_line = lines[line_num - 1]
            if old_line.endswith('\n'):
                lines[line_num - 1] = new_content + '\n'
            else:
                lines[line_num - 1] = new_content
            
            # 合并内容
            full_content = ''.join(lines)
            
            # AST Safety Scan (如果是Python文件)
            if target_path.suffix == ".py":
                is_safe, violations = self.safety_scanner.scan(full_content)
                if not is_safe:
                    return ExecutorResult(
                        success=False,
                        blocked=True,
                        block_reason="AST安全扫描发现危险代码",
                        error=str([{"line": v.line, "type": v.type, "message": v.message} for v in violations])
                    )
            
            # 写入文件
            target_path.write_text(full_content, encoding="utf-8")
            
            return ExecutorResult(
                success=True, 
                output=f"已替换第{line_num}行: {path}"
            )
        except Exception as e:
            return ExecutorResult(success=False, error=str(e))
    
    def _execute_replace_text(self, params: Dict[str, Any]) -> ExecutorResult:
        """执行replace_text - 替换指定文本内容（局部修改，不是覆盖整个文件）
        
        用于修复代码中的特定问题，例如把 'return a + b' 替换成 'return a * b'
        """
        path = params.get("path", "")
        old_text = params.get("old_text", "")
        new_text = params.get("new_text", "")
        
        if not path or not old_text:
            return ExecutorResult(success=False, error="缺少path或old_text参数")
        
        try:
            target_path = self._resolve_path(path)
            if not target_path.exists():
                return ExecutorResult(success=False, error=f"文件不存在: {path}")
            
            # 读取文件
            content = target_path.read_text(encoding="utf-8")
            
            # 检查旧文本是否存在
            if old_text not in content:
                return ExecutorResult(
                    success=False, 
                    error=f"未找到要替换的文本: '{old_text}'"
                )
            
            # 替换文本
            new_content = content.replace(old_text, new_text)
            
            # AST Safety Scan (如果是Python文件)
            if target_path.suffix == ".py":
                is_safe, violations = self.safety_scanner.scan(new_content)
                if not is_safe:
                    return ExecutorResult(
                        success=False,
                        blocked=True,
                        block_reason="AST安全扫描发现危险代码",
                        error=str([{"line": v.line, "type": v.type, "message": v.message} for v in violations])
                    )
            
            # 写入文件
            target_path.write_text(new_content, encoding="utf-8")
            
            return ExecutorResult(
                success=True, 
                output=f"已替换文本: {path}"
            )
        except Exception as e:
            return ExecutorResult(success=False, error=str(e))
    
    def _execute_bash(self, params: Dict[str, Any]) -> ExecutorResult:
        """执行bash - 沙箱执行"""
        command = params.get("command", "")
        
        try:
            # 权限检查
            allowed, reason = self.permission_checker.check_command(command)
            if not allowed:
                return ExecutorResult(
                    success=False,
                    blocked=True,
                    block_reason=reason
                )
            
            # 沙箱执行
            args = shlex.split(command)
            result = subprocess.run(
                args,
                cwd=str(self.workspace_root),
                capture_output=True,
                text=True,
                timeout=30
            )
            
            # PostBash Hook
            self.hook_manager.on_post_bash(
                command,
                result.stdout,
                result.stderr,
                result.returncode
            )
            
            return ExecutorResult(
                success=result.returncode == 0,
                output=result.stdout,
                error=result.stderr
            )
        except Exception as e:
            return ExecutorResult(success=False, error=str(e))
    
    def _execute_grep(self, params: Dict[str, Any]) -> ExecutorResult:
        """执行grep"""
        pattern = params.get("pattern", "")
        path = params.get("path", ".")
        
        try:
            target_path = self._resolve_path(path)
            matches = []
            
            if target_path.is_file():
                with open(target_path, "r", encoding="utf-8") as f:
                    for i, line in enumerate(f, 1):
                        if pattern in line:
                            matches.append(f"{target_path}:{i}:{line.rstrip()}")
            elif target_path.is_dir():
                for file_path in target_path.rglob("*"):
                    # Skip hidden directories and non-text files
                    if any(part.startswith(".") for part in file_path.parts):
                        continue
                    if file_path.is_file() and file_path.suffix in [".py", ".md", ".txt", ".yaml", ".yml", ".json", ".toml", ".ini", ".cfg"]:
                        with open(file_path, "r", encoding="utf-8") as f:
                            for i, line in enumerate(f, 1):
                                if pattern in line:
                                    matches.append(f"{file_path.relative_to(self.workspace_root)}:{i}:{line.rstrip()}")
            
            return ExecutorResult(success=True, output="\n".join(matches))
        except Exception as e:
            return ExecutorResult(success=False, error=str(e))
    
    def _execute_ls(self, params: Dict[str, Any]) -> ExecutorResult:
        """执行ls"""
        path = params.get("path", ".")
        
        try:
            target_path = self._resolve_path(path)
            if not target_path.exists():
                return ExecutorResult(success=False, error=f"路径不存在: {path}")
            
            items = []
            for item in target_path.iterdir():
                items.append(f"{'[DIR]' if item.is_dir() else '[FILE]'} {item.name}")
            
            return ExecutorResult(success=True, output="\n".join(items))
        except Exception as e:
            return ExecutorResult(success=False, error=str(e))
