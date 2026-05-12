"""
planner/rule.py
纯规则路由器（简单实现）
"""
from typing import Dict, Any, List, Tuple
import re
from .base import BasePlanner, PlannerMode


class RulePlanner(BasePlanner):
    """纯规则路由器"""

    MODE = PlannerMode.RULE

    def plan(self, task: str, history: List[Dict]) -> Tuple[str, Dict, Dict]:
        """基于规则的规划"""
        task_lower = task.lower()
        decision_info = {
            "routing_decision": "rule",
            "mode": "rule"
        }

        if any(w in task_lower for w in ["read", "show", "查看"]):
            path = self._extract_path(task)
            return "read", {"path": path}, decision_info

        elif any(w in task_lower for w in ["write", "create", "创建"]):
            path = self._extract_path(task)
            content = "# new file\nprint('hello')\n"
            return "write", {"path": path, "content": content}, decision_info

        elif any(w in task_lower for w in ["list", "ls", "目录"]):
            return "ls", {"path": "."}, decision_info

        elif any(w in task_lower for w in ["grep", "search", "搜索"]):
            pattern = "TODO" if "TODO" in task else "print"
            return "grep", {"pattern": pattern, "path": "."}, decision_info

        elif any(w in task_lower for w in ["test", "pytest", "测试"]):
            return "bash", {"command": "python -m pytest -v"}, decision_info

        elif any(w in task_lower for w in ["run", "execute", "执行"]):
            return "bash", {"command": "echo done"}, decision_info

        decision_info["routing_decision"] = "final"
        return "final", {}, decision_info

    def reset(self):
        pass  # Rule 无状态，无需重置

    def _extract_path(self, task: str) -> str:
        """提取路径"""
        patterns = [
            r'["\']([^"\']+\.[a-zA-Z0-9]+)["\']',
            r'\b([a-zA-Z_./][a-zA-Z0-9_./\-]*\.(?:py|txt|md))\b',
        ]
        for p in patterns:
            m = re.search(p, task)
            if m:
                return m.group(1)
        return ""
