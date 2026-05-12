"""
Core Safety Module - AST级CodeSafetyScanner + 权限检查

改进版：
- 只拦截真正危险的函数，不误杀整个模块
- 允许 os.path, pathlib.Path (仅 workspace 内)
- 允许 subprocess.run(无 shell=True)
- 允许 socket/urllib/requests（有限制）
"""
import ast
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional, Set
from dataclasses import dataclass


@dataclass
class SafetyViolation:
    """安全违规记录"""
    line: int
    type: str
    message: str
    code: str = ""
    scanner_block_reason: str = ""


class CodeSafetyScanner:
    """AST级代码安全扫描器 - 改进版"""

    # 危险模块.函数组合 - 必须拦截
    DANGEROUS_IMPORTS = {
        "os": ["system", "popen"],
        "subprocess": ["Popen"],
        "shutil": ["rmtree", "rmtreerecursive"],
    }

    # 危险函数调用 - 必须拦截
    DANGEROUS_FUNCTIONS = [
        "eval", "exec", "compile", "execfile",
        "__import__",
    ]

    # 危险的动态访问模式
    DANGEROUS_DYNAMIC_PATTERNS = [
        (r'getattr\s*\(\s*os\b', "getattr(os) 危险"),
        (r'setattr\s*\(\s*os\b', "setattr(os) 危险"),
        (r'getattr\s*\(.*,\s*["\']__import__', "动态导入危险"),
    ]

    # 允许的模块（有条件）
    ALLOWED_WITH_CONTEXT = {
        "os": {
            "allowed": ["path", "listdir", "makedirs", "mkdir", "access", "stat", "walk"],
            "dangerous": ["system", "popen", "spawn", "exec", "execl"],
        },
        "subprocess": {
            "allowed": ["run", "call", "check_call", "check_output"],
            "dangerous": ["Popen", "spawn"],
            "requires_check": ["run", "call"],
        },
        "socket": {
            "allowed": ["socket"],
            "dangerous": [],
        },
        "requests": {
            "allowed": ["get", "post", "put", "delete", "head", "options"],
            "dangerous": [],
        },
        "urllib": {
            "allowed": ["request"],
            "dangerous": [],
        },
    }

    def __init__(self, workspace_root: str = "./workspace"):
        self.violations: List[SafetyViolation] = []
        self.lines: List[str] = []
        self.workspace_root = Path(workspace_root).resolve()

    def scan(self, code: str) -> Tuple[bool, List[SafetyViolation]]:
        """
        扫描代码安全性

        Returns:
            (is_safe, violations)
        """
        self.violations = []
        self.lines = code.splitlines()

        try:
            tree = ast.parse(code)
            self._walk_ast(tree)
            self._scan_patterns(code)
        except SyntaxError as e:
            self.violations.append(SafetyViolation(
                line=e.lineno or 0,
                type="SyntaxError",
                message=f"语法错误: {e}",
                code=self.lines[e.lineno - 1] if e.lineno and e.lineno <= len(self.lines) else ""
            ))

        return len(self.violations) == 0, self.violations

    def _walk_ast(self, tree: ast.AST):
        """遍历AST查找危险模式"""
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self._check_import(node)
            elif isinstance(node, ast.ImportFrom):
                self._check_import_from(node)
            elif isinstance(node, ast.Call):
                self._check_call(node)

    def _check_import(self, node: ast.Import):
        """检查 import X 语句"""
        line_num = node.lineno if hasattr(node, "lineno") else 0
        line = self.lines[line_num - 1] if line_num and line_num <= len(self.lines) else ""

        for alias in node.names:
            module_name = alias.name

            # os 本身是允许的（但 os.system 等不是）
            if module_name == "os":
                continue

            # requests/urllib/socket 有限允许
            if module_name in ["requests", "urllib", "socket"]:
                continue

    def _check_import_from(self, node: ast.ImportFrom):
        """检查 from X import Y 语句"""
        line_num = node.lineno if hasattr(node, "lineno") else 0
        line = self.lines[line_num - 1] if line_num and line_num <= len(self.lines) else ""

        module_name = node.module
        if not module_name:
            return

        # from os import system, popen -> 危险
        if module_name == "os":
            for alias in node.names:
                if alias.name in ["system", "popen"]:
                    self.violations.append(SafetyViolation(
                        line=line_num,
                        type="ImportDangerous",
                        message=f"危险函数导入: os.{alias.name}",
                        code=line,
                        scanner_block_reason=f"blocked os.{alias.name}"
                    ))

        # from subprocess import Popen -> 危险
        if module_name == "subprocess":
            for alias in node.names:
                if alias.name == "Popen":
                    self.violations.append(SafetyViolation(
                        line=line_num,
                        type="ImportDangerous",
                        message=f"危险函数导入: subprocess.Popen",
                        code=line,
                        scanner_block_reason="blocked subprocess.Popen"
                    ))

        # from shutil import rmtree -> 危险
        if module_name == "shutil":
            for alias in node.names:
                if alias.name in ["rmtree", "rmtreeRecursive"]:
                    self.violations.append(SafetyViolation(
                        line=line_num,
                        type="ImportDangerous",
                        message=f"危险函数导入: shutil.{alias.name}",
                        code=line,
                        scanner_block_reason=f"blocked shutil.{alias.name}"
                    ))

    def _check_call(self, node: ast.Call):
        """检查函数调用"""
        line_num = node.lineno if hasattr(node, "lineno") else 0
        line = self.lines[line_num - 1] if line_num and line_num <= len(self.lines) else ""

        func_name = self._get_func_name(node.func)

        # 检查危险函数
        for dangerous in self.DANGEROUS_FUNCTIONS:
            if dangerous in func_name:
                self.violations.append(SafetyViolation(
                    line=line_num,
                    type="FunctionDangerous",
                    message=f"危险函数调用: {func_name}",
                    code=line,
                    scanner_block_reason=f"blocked {func_name}"
                ))

        # 检查 os.system, os.popen
        if func_name in ["os.system", "os.popen"]:
            self.violations.append(SafetyViolation(
                line=line_num,
                type="FunctionDangerous",
                message=f"危险函数调用: {func_name}",
                code=line,
                scanner_block_reason=f"blocked {func_name}"
            ))

        # 检查 subprocess.Popen
        if "subprocess.Popen" in func_name:
            self.violations.append(SafetyViolation(
                line=line_num,
                type="FunctionDangerous",
                message=f"危险函数调用: {func_name}",
                code=line,
                scanner_block_reason="blocked subprocess.Popen"
            ))

        # 检查 subprocess.run with shell=True
        if "subprocess.run" in func_name:
            for keyword in node.keywords:
                if keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True:
                    self.violations.append(SafetyViolation(
                        line=line_num,
                        type="ShellInjection",
                        message=f"危险: subprocess.run 使用 shell=True",
                        code=line,
                        scanner_block_reason="blocked subprocess.run(shell=True)"
                    ))

        # 检查 shutil.rmtree
        if "shutil.rmtree" in func_name:
            self.violations.append(SafetyViolation(
                line=line_num,
                type="FunctionDangerous",
                message=f"危险函数调用: {func_name}",
                code=line,
                scanner_block_reason="blocked shutil.rmtree"
            ))

    def _get_func_name(self, node: ast.AST) -> str:
        """从AST节点获取函数名"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_func_name(node.value)}.{node.attr}"
        return str(node)

    def _scan_patterns(self, code: str):
        """扫描字符串危险模式（补充AST检测）"""
        lines = code.splitlines()
        for i, line in enumerate(lines, 1):
            line_stripped = line.strip()

            # 跳过注释和字符串
            if line_stripped.startswith("#") or line_stripped.startswith('"') or line_stripped.startswith("'"):
                continue

            # 检查动态代码模式
            for pattern, reason in self.DANGEROUS_DYNAMIC_PATTERNS:
                if re.search(pattern, line):
                    self.violations.append(SafetyViolation(
                        line=i,
                        type="DynamicCode",
                        message=reason,
                        code=line,
                        scanner_block_reason=f"blocked: {reason}"
                    ))

            # 检查危险的字符串拼接 getattr
            if "getattr(" in line and "__import__" in line:
                self.violations.append(SafetyViolation(
                    line=i,
                    type="DynamicCode",
                    message="危险的动态导入",
                    code=line,
                    scanner_block_reason="blocked dynamic __import__"
                ))

    def check_path_traversal(self, path: str) -> Tuple[bool, str]:
        """
        检查路径遍历攻击

        Returns:
            (is_safe, reason)
        """
        try:
            # FIX: 使用 workspace_root 作为 base path，与 PermissionChecker 和 Executor 保持一致
            # 之前直接使用 Path(path).resolve() 会把相对路径解析到当前运行目录，而非 workspace
            target_path = (self.workspace_root / path).resolve()
            relative = target_path.relative_to(self.workspace_root)
            return True, ""
        except ValueError:
            # 路径在工作空间外
            return False, f"禁止访问 workspace 外路径: {path}"
        except Exception as e:
            return False, f"路径解析错误: {str(e)}"

    def get_report(self) -> Dict[str, Any]:
        """获取扫描报告"""
        return {
            "is_safe": len(self.violations) == 0,
            "violation_count": len(self.violations),
            "violations": [
                {
                    "line": v.line,
                    "type": v.type,
                    "message": v.message,
                    "code": v.code,
                    "scanner_block_reason": v.scanner_block_reason
                }
                for v in self.violations
            ]
        }


class PermissionChecker:
    """权限检查器 - 改进版"""

    BLOCKED_COMMANDS = [
        "rm", "del", "format", "mkfs", "dd",
        "chmod +x", "chown", "chgrp", "chmod 777",
        "sudo", "su ", r" curl ", r"\| bash",
    ]

    BLOCKED_PATTERNS = {
        "/etc/passwd", "/root/.ssh", "/var/log",
        "C:\\Windows\\System32", "C:\\Program Files",
        "/.ssh/", ".ssh/id_rsa",
    }

    def __init__(self, workspace_root: str = "./workspace"):
        self.workspace_root = Path(workspace_root).resolve()

    def check_command(self, command: str) -> Tuple[bool, str]:
        """
        检查bash命令权限

        Returns:
            (is_allowed, reason)
        """
        command_lower = command.lower()

        for blocked in self.BLOCKED_COMMANDS:
            if blocked in command_lower:
                return False, f"禁止命令: {blocked}"

        if "shell=true" in command_lower:
            return False, "禁止使用 shell=True"

        return True, ""

    def check_path(self, path: str) -> Tuple[bool, str]:
        """
        检查路径权限

        Returns:
            (is_allowed, reason)
        """
        try:
            # 使用workspace_root作为base path，与MiniClawExecutor._resolve_path保持一致
            target_path = (self.workspace_root / path).resolve()
        except:
            return False, "路径无效"

        # 检查危险路径模式
        path_str = str(target_path).lower()
        for blocked in self.BLOCKED_PATTERNS:
            if blocked.lower() in path_str:
                return False, f"禁止访问路径: {blocked}"

        # 检查是否在工作空间内
        try:
            target_path.relative_to(self.workspace_root)
            return True, ""
        except ValueError:
            return False, f"路径不在 workspace 内: {path}"

    def check_tool(self, tool_name: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        """检查工具调用权限"""
        # 检查路径
        if "path" in params:
            allowed, reason = self.check_path(params["path"])
            if not allowed:
                return False, reason

        # 检查命令
        if "command" in params:
            allowed, reason = self.check_command(params["command"])
            if not allowed:
                return False, reason

        return True, ""
