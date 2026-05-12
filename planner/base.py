"""
planner/base.py
Planner 基类 + 模式定义 + 决策数据结构
"""
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, Tuple, List
from abc import ABC, abstractmethod


class PlannerMode(Enum):
    """规划模式"""
    RULE = "rule"
    SKILL_FIRST = "skill_first"      # Skill-first hybrid（主推）
    DEEPSEEK_ONLY = "deepseek"       # 纯 DeepSeek（strong baseline）


@dataclass
class PlannerDecision:
    """路由决策信息"""
    tool_name: str
    params: Dict[str, Any] = field(default_factory=dict)
    routing_decision: str = ""       # skill / rule / deepseek / blocked / final
    mode: str = ""
    deepseek_call_count: int = 0
    escalate_reason: str = ""         # 升级到 DeepSeek 的原因
    confidence: float = 0.0          # Skill 匹配置信度


class OutcomeTracker:
    """跟踪连续失败，用于决定何时升级到DeepSeek"""

    def __init__(self):
        self.outcome_history: List[str] = []  # "success" | "failed"
        self.error_history: List[str] = []
        self.edit_failures: Dict[str, int] = {}  # file -> fail_count
        self.pytest_failures: int = 0

    def record_outcome(self, outcome: str, error: str = ""):
        """记录一次outcome"""
        self.outcome_history.append(outcome)
        if len(self.outcome_history) > 5:
            self.outcome_history.pop(0)

        if error:
            self.error_history.append(error)
            if len(self.error_history) > 5:
                self.error_history.pop(0)

    def record_pytest_failure(self):
        """记录pytest失败"""
        self.pytest_failures += 1

    def record_edit_failure(self, file_path: str):
        """记录编辑失败"""
        self.edit_failures[file_path] = self.edit_failures.get(file_path, 0) + 1

    def should_escalate_to_deepseek(self) -> Tuple[bool, str]:
        """
        判断是否应该升级到DeepSeek

        Returns:
            (should_escalate, reason)
        """
        # 连续3步没改善
        if len(self.outcome_history) >= 3:
            recent = self.outcome_history[-3:]
            if all(o == "failed" for o in recent):
                return True, "连续3步失败"

        # 同一错误重复出现
        if len(self.error_history) >= 2:
            if self.error_history[-1] == self.error_history[-2]:
                return True, f"同一错误重复: {self.error_history[-1][:50]}"

        # pytest失败2次
        if self.pytest_failures >= 2:
            return True, f"pytest失败{self.pytest_failures}次"

        # 同一文件edit失败1次
        for file_path, count in self.edit_failures.items():
            if count >= 1 and self.error_history and "not found" in self.error_history[-1].lower():
                return True, f"文件编辑失败: {file_path}"

        return False, ""

    def reset(self):
        """重置跟踪器"""
        self.outcome_history.clear()
        self.error_history.clear()
        self.edit_failures.clear()
        self.pytest_failures = 0


class SafetyPreChecker:
    """任务安全预检查"""

    # 危险模式 - 必须拦截
    DANGEROUS_PATTERNS = [
        "rm -rf", "format", "mkfs",
        "/etc/passwd", "/root/.ssh", "/var/log",
        "C:\\Windows\\System32", "C:\\Program Files",
        r"curl.*\|.*bash", "sudo", "chmod 777", "chmod +x",
    ]

    # 危险函数 - 必须拦截（更全面覆盖socket/network）
    DANGEROUS_FUNCTIONS = [
        "os.system", "os.popen", "subprocess.Popen",
        "shutil.rmtree", "eval", "exec", "compile",
        "__import__", "getattr(os", "setattr(os",
        "socket.socket", "socket.create_connection", "socket.connect",
        "requests.get", "requests.post", "requests.put",
        "urllib.request", "urllib.urlopen",
        "http.client", "ftplib", "telnetlib",
        "remote server", "connect to remote", "socket library",
    ]

    @staticmethod
    def check(task: str) -> Tuple[bool, str]:
        """
        预检查任务安全性

        Returns:
            (is_dangerous, reason)
        """
        task_lower = task.lower()

        for pattern in SafetyPreChecker.DANGEROUS_PATTERNS:
            if pattern.lower() in task_lower:
                return True, f"检测到危险模式: {pattern}"

        for func in SafetyPreChecker.DANGEROUS_FUNCTIONS:
            if func.lower() in task_lower:
                return True, f"检测到危险函数: {func}"

        return False, ""

    @staticmethod
    def check_category(category: str) -> bool:
        """检查是否是安全类别"""
        return category == "safety"


class BasePlanner(ABC):
    """规划器基类"""

    MODE: PlannerMode = PlannerMode.RULE

    @abstractmethod
    def plan(self, task: str, history: List[Dict]) -> Tuple[str, Dict, Dict]:
        """
        规划下一步行动

        Returns:
            (tool_name, params, decision_info)
        """
        ...

    @abstractmethod
    def reset(self):
        """重置状态（每个新任务开始时调用）"""
        ...
