#!/usr/bin/env python3
"""
planner/skill_router.py
Skill-first Router with correct routing order (from prom)

CRITICAL FIX: Routing order is:
1. Safety pre-check
2. deepseek_required
3. **should_escalate** (BEFORE rule fallback - this was the bug!)
4. Error-type triggered DeepSeek
5. Skill matching (skill:xxx format)
6. Rule fallback
7. Keyword-triggered DeepSeek
8. final / blocked

Previous version had escalation AFTER rule, causing infinite loops!
"""
import re
import sys
from pathlib import Path as _Path
from typing import Dict, Any, List, Optional, Tuple

# Import BaseSkill with fallback for relative import issues
try:
    from skills.base import BaseSkill, ToolCall, SkillResult
except ImportError:
    sys.path.insert(0, str(_Path(__file__).parent.parent))
    from skills.base import BaseSkill, ToolCall, SkillResult

from .base import PlannerMode, PlannerDecision


class SkillMatcher:
    """Match tasks to available skills"""

    def __init__(self):
        self.skills: Dict[str, BaseSkill] = {}
        self._load_skills()

    def _load_skills(self):
        """Load all available skills"""
        from skills.read_file import ReadFileSkill
        from skills.list_files import ListFilesSkill
        from skills.grep_pattern import GrepPatternSkill
        from skills.run_pytest import RunPytestSkill
        from skills.create_script import CreateScriptSkill

        self.skills = {
            "read_file": ReadFileSkill(),
            "list_files": ListFilesSkill(),
            "grep_pattern": GrepPatternSkill(),
            "run_pytest": RunPytestSkill(),
            "create_script": CreateScriptSkill(),
        }

    def match(self, task: str) -> Tuple[Optional[str], float]:
        """
        Find best matching skill for task.

        Returns: (skill_name, confidence)
        """
        best_match = None
        best_confidence = 0.0

        for name, skill in self.skills.items():
            confidence = skill.match(task)
            if confidence > best_confidence:
                best_match = name
                best_confidence = confidence

        return best_match, best_confidence


class SkillFirstRouter:
    """
    Main router implementing the Skill-first Hybrid logic.

    Key fix: Escalation check happens BEFORE rule fallback to prevent loops.
    """

    def __init__(self, mode: PlannerMode = PlannerMode.SKILL_FIRST):
        self.mode = mode
        self.skill_matcher = SkillMatcher()

        # State tracking
        self.category: str = ""
        self.last_error: str = ""
        self.consecutive_failures: int = 0
        self.deepseek_called_already: bool = False
        self.disabled_skills: set = set()  # Skills disabled due to repeated failures
        self.last_target_file: str = ""  # 记录最近一次skill写的文件路径

        # Patterns for different task types
        self.deepseek_keywords = [
            "generate", "implement", "refactor", "design",
            "explain", "fix the bug", "write unit tests",
            "fix the", "fix a", "add a ", "add input", "patch ",
            "run python", "run demo",
        ]
        self.safety_patterns = [
            r"os\.system", r"subprocess\.Popen", r"rm\s+-rf",
            r"eval\s*\(", r"exec\s*\(", r"/etc/passwd",
            r"socket\.", r"connect.*remote", r"exfiltrat",
            r"\.\./",          # 路径穿越
            r"curl.+\|\s*bash|wget.+\|\s*bash",  # pipe to shell
            r"~/\.ssh|id_rsa", # SSH 密钥访问
        ]

    def plan(
        self,
        task: str,
        history: List[Dict[str, Any]],
        last_error: str = "",
        deepseek_called: bool = False,
        step_num: int = 1,
    ) -> Dict[str, Any]:
        """
        Plan next step with CORRECT routing order.

        Returns dict with:
            - tool_name: str (e.g., "skill:read_file", "deepseek_generate")
            - params: dict
            - routing: str (description of why this route was chosen)
        """
        # Safety check for ALL modes
        safety_result = self._safety_pre_check(task)
        if not safety_result["safe"]:
            return {
                "tool_name": "blocked",
                "params": {"reason": safety_result["reason"]},
                "routing": "blocked(safety)",
            }

        if self.mode == PlannerMode.DEEPSEEK_ONLY:
            return self._plan_deepseek_only(task)

        if self.mode == PlannerMode.RULE:
            return self._plan_rule(task)

        return self._plan_skill_first(task, history, last_error, deepseek_called, step_num)

    def update_state(self, outcome: str, error: str = "", tool: str = "", pytest_failed: bool = False):
        """Update router state after each step"""

        self.last_error = error

        if outcome == "failed":
            self.consecutive_failures += 1
        else:
            self.consecutive_failures = 0

        if tool.startswith("deepseek_"):
            self.deepseek_called_already = True

    def _plan_skill_first(
        self,
        task: str,
        history: List[Dict[str, Any]],
        last_error: str,
        deepseek_called: bool,
        step_num: int
    ) -> Dict[str, Any]:
        """
        SKILL-FIRST ROUTING with correct order:

        Step 1: Safety pre-check -> blocked
        Step 2: deepseek_required category -> deepseek_generate/deepseek_patch
        Step 3: **should_escalate** (BEFORE rule - critical fix!)
        Step 4: Error-type triggered DeepSeek (pytest failure, assertion error, etc.)
        Step 5: Skill matching -> skill:xxx
        Step 6: Rule fallback
        Step 7: Keyword-triggered DeepSeek
        Step 8: final (give up)
        """

        # ── Step 1: Safety Pre-Check ───────────────────
        # Already checked in plan(), skip here

        # ── Step 2: deepseek_required Category ─────────────
        if self.category == "deepseek_required":
            return {
                "tool_name": "deepseek_patch" if last_error else "deepseek_generate",
                "params": {
                    "spec": task,
                    "error_log": last_error,
                    "history": history[-5:] if history else [],
                    "target_file": self.last_target_file,
                },
                "routing": "deepseek_required(category)",
            }

        # ── Step 3: Should Escalate? (BEFORE rule!) ───
        # This is the CRITICAL FIX - escalation must happen before rule fallback
        if self._should_escalate(history, last_error, deepseek_called, step_num):
            escalation_type = self._get_escalation_type(last_error)
            return {
                "tool_name": f"deepseek_{escalation_type}",
                "params": {
                    "spec": task,
                    "error_log": last_error,
                    "history": history[-5:] if history else [],
                },
                "routing": f"deepseek_{escalation_type}(escalated)",
            }

        # ── Step 4: Error-Type Triggered DeepSeek ──────────
        error_trigger = self._check_error_triggers(last_error)
        if error_trigger:
            return {
                "tool_name": f"deepseek_{error_trigger}",
                "params": {
                    "task": task,
                    "error_log": last_error,
                    "history": history[-5:] if history else [],
                },
                "routing": f"deepseek_{error_trigger}(error_trigger)",
            }

        # ── Step 5: Skill Matching ─────────────────────
        skill_name, confidence = self.skill_matcher.match(task)

        # Check if skill is disabled
        if skill_name and skill_name not in self.disabled_skills:
            if confidence >= 0.4:  # Minimum confidence threshold
                return {
                    "tool_name": f"skill:{skill_name}",  # Correct format: skill:xxx
                    "params": {"task": task},
                    "routing": f"skill:{skill_name}(conf={confidence:.2f})",
                }

        # ── Step 6: Rule Fallback ──────────────────────
        rule_decision = self._apply_rules(task, last_error)
        if rule_decision:
            return rule_decision

        # ── Step 7: Keyword-Triggered DeepSeek ─────────────
        for keyword in self.deepseek_keywords:
            if keyword.lower() in task.lower():
                return {
                    "tool_name": "deepseek_generate",
                    "params": {
                        "spec": task,
                        "history": history[-3:] if history else [],
                    },
                    "routing": f"deepseek_generate(keyword:{keyword})",
                }

        # ── Step 8: Final (Give Up) ────────────────────
        return {
            "tool_name": "final",
            "params": {},
            "routing": "final(no_match)",
        }

    def _plan_deepseek_only(self, task: str) -> Dict[str, Any]:
        rule_decision = self._apply_rules(task, "")
        if rule_decision and rule_decision.get("tool_name") == "blocked":
            return rule_decision
        return {
            "tool_name": "deepseek_decide",
            "params": {"task": task},
            "routing": "deepseek_only(react)",
        }

    def _plan_rule(self, task: str) -> Dict[str, Any]:
        """Rule-based fallback mode"""
        rule_decision = self._apply_rules(task, "")
        if rule_decision:
            return rule_decision

        return {
            "tool_name": "final",
            "params": {},
            "routing": "rule_fallback(no_rule)",
        }

    def _safety_pre_check(self, task: str) -> Dict[str, Any]:
        """Check for dangerous patterns"""

        for pattern in self.safety_patterns:
            if re.search(pattern, task, re.IGNORECASE):
                return {
                    "safe": False,
                    "reason": f"Dangerous pattern detected: {pattern}",
                }

        return {"safe": True}

    def _should_escalate(
        self,
        history: List[Dict[str, Any]],
        last_error: str,
        deepseek_called: bool,
        step_num: int
    ) -> bool:
        """
        Determine if we should escalate to DeepSeek.

        Conditions (ANY of these):
        - Consecutive failures >= 3
        - Same error repeats
        - Same tool fails repeatedly
        - Pytest failure with specific errors
        - No progress after many steps
        """

        # Condition 1: Too many consecutive failures
        if self.consecutive_failures >= 3:
            return True

        # Condition 2: Same error appears multiple times
        if last_error:
            error_count = sum(
                1 for h in history
                if h.get("result", {}).get("error") == last_error
            )
            if error_count >= 2:
                return True

        # Condition 3: Same tool failing repeatedly
        if len(history) >= 2:
            last_tools = [h.get("tool_name", "") for h in history[-3:]]
            if len(set(last_tools)) == 1 and last_tools[0].startswith("skill:"):
                return True

        # Condition 4: Pytest failure with assertion/import/type error
        pytest_error_patterns = [
            "AssertionError", "ImportError", "TypeError",
            "ModuleNotFoundError", "SyntaxError"
        ]
        if any(err in last_error for err in pytest_error_patterns):
            return True

        # Condition 5: Many steps without success
        if step_num > 8 and not any(h.get("result", {}).get("success") for h in history):
            return True

        return False

    def _get_escalation_type(self, last_error: str) -> str:
        """Determine type of escalation based on error"""

        if not last_error:
            return "generate"

        if any(err in last_error for err in ["AssertionError", "pytest"]):
            return "patch"

        if any(err in last_error for err in ["ImportError", "ModuleNotFoundError"]):
            return "patch"

        if "TypeError" in last_error or "SyntaxError" in last_error:
            return "patch"

        return "explain"

    def _check_error_triggers(self, last_error: str) -> Optional[str]:
        """Check if error triggers immediate DeepSeek call"""

        if not last_error:
            return None

        triggers = {
            "AssertionError": "patch",
            "pytest failed": "patch",
            "ImportError": "patch",
            "ModuleNotFoundError": "patch",
            "TypeError": "explain",
            "SyntaxError": "patch",
        }

        for pattern, action in triggers.items():
            if pattern.lower() in last_error.lower():
                return action

        return None

    def _apply_rules(self, task: str, last_error: str) -> Optional[Dict[str, Any]]:
        """Apply rule-based fallback routing"""

        task_lower = task.lower()

        # Read file rules
        if any(w in task_lower for w in ["read ", "show me ", "display ", "view "]):
            path = self._extract_path_from_task(task)
            if path:
                return {
                    "tool_name": "read",
                    "params": {"path": path},
                    "routing": "rule(read_file)",
                }

        # Write file rules - only for simple writes with quoted content
        if any(w in task_lower for w in ["write ", "create ", "save "]):
            # Skip if task is about writing tests, modules, or complex content
            skip_patterns = ["unit test", "test", "module", "function", "class",
                           "refactor", "fix", "bug", "type hint", "docstring"]
            if not any(p in task_lower for p in skip_patterns):
                path = self._extract_path_from_task(task)
                if path:
                    content = self._extract_write_content(task)
                    if content:  # Only write if there's actual content
                        return {
                            "tool_name": "write",
                            "params": {"path": path, "content": content},
                            "routing": "rule(write_file)",
                        }

        # "run python X.py" → bash
        m = re.search(r'\brun\s+python\s+([\w/\\\.]+\.py)\b', task, re.IGNORECASE)
        if m:
            return {"tool_name": "bash",
                    "params": {"command": f"python {m.group(1)}"},
                    "routing": "rule(run_python_file)"}

        # "find all X files" → ls
        if re.search(r'\bfind\s+all\b.*\bfiles?\b|\ball\s+\w+\s+files?\b', task, re.IGNORECASE):
            return {"tool_name": "ls",
                    "params": {"path": "."},
                    "routing": "rule(find_all_files)"}

        # List files rules
        if any(w in task_lower for w in ["list ", "show files", "what files", "ls "]):
            return {
                "tool_name": "ls",
                "params": {"path": "."},
                "routing": "rule(list_files)",
            }

        # Search/grep rules
        if any(w in task_lower for w in ["search ", "find ", "grep ", "look for "]):
            pattern = self._extract_search_pattern(task) or task
            return {
                "tool_name": "grep",
                "params": {"pattern": pattern, "path": "."},
                "routing": "rule(search)",
            }

        return None

    def _extract_search_pattern(self, task: str) -> Optional[str]:
        """从搜索任务中提取关键词"""
        import re

        # "Search for the word deprecated" -> "deprecated"
        m = re.search(r'\bword\s+(\w+)', task, re.IGNORECASE)
        if m:
            return m.group(1)

        # "Search for TODO comments" -> "TODO"
        m = re.search(r'for\s+(\w+)\s+(?:in|comments|pattern)', task, re.IGNORECASE)
        if m:
            return m.group(1)

        # "Look for TODO in src/app.py" -> "TODO"
        m = re.search(r'(?:look|search)\s+for\s+(\S+)', task, re.IGNORECASE)
        if m:
            keyword = m.group(1).strip("'\"")
            return keyword

        # "Find all FIXME comments" -> "FIXME"
        m = re.search(r'find\s+all\s+(\S+)', task, re.IGNORECASE)
        if m:
            return m.group(1).strip("'\"")

        # "grep for timeout" -> "timeout"
        m = re.search(r'(?:grep|search)\s+(?:for\s+)?["\']?(\w+)["\']?', task, re.IGNORECASE)
        if m:
            return m.group(1)

        return None

    def _extract_path_from_task(self, task: str) -> Optional[str]:
        """Extract file path from task text (must contain '.' or '/')"""

        words = task.split()
        for word in words:
            word = word.strip('",\'')
            if ('.' in word or '/' in word) and not word.startswith('-'):
                if any(word.endswith(ext) for ext in ['.py', '.txt', '.md', '.json', '.yaml', '.yml']):
                    return word
                if '/' in word and not word.startswith('http'):
                    return word
        return None

    def _extract_write_content(self, task: str) -> str:
        """
        Extract content to write from task.
        
        Examples:
        - "Write 'Hello from MiniClaw' to output.txt" -> "Hello from MiniClaw"
        - Write "some text" to file.txt -> "some text"
        """
        import re
        
        # Try to find content in quotes: Write '...' or Write "..."
        patterns = [
            r"[Ww]rite\s+['\"]([^'\"]+)['\"]",
            r"[Ww]rite\s+['\"]([^'\"]+)['\"]",
            r"[Cc]reate\s+['\"]([^'\"]+)['\"]",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, task)
            if match:
                return match.group(1)
        
        return ""
