#!/usr/bin/env python3
"""
benchmark/runner.py
端到端基准测试：运行真实的 agent 循环，验证预期结果

使用方法：
    python benchmark/runner.py --modes skill_first,rule,deepseek
"""
import sys
import json
import yaml
import time
import argparse
from pathlib import Path
from typing import Dict, Any, List, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))

from agent import MiniClawAgent
from planner import PlannerMode
import shutil


def reset_workspace(workspace: Path) -> None:
    """重置工作空间到包含所有 benchmark fixture 文件的初始状态"""
    # Remove all files
    for item in workspace.iterdir():
        if item.name == ".miniclaw_traces":
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()

    # Recreate complete benchmark fixture tree (mirrors setup_workspace.py)
    for d in ["src", "docs", "tests", "scripts", "mypackage"]:
        (workspace / d).mkdir(parents=True, exist_ok=True)

    (workspace / "README.md").write_text("# MiniClaw Workspace\nThis is the sandbox working directory.\nMiniClaw is a skill-first agent runtime.\n")
    (workspace / "test.txt").write_text("Hello from MiniClaw\nTODO: add more tests\nFIXME: handle edge cases\n")
    (workspace / "src" / "utils.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n\ndef subtract(a, b):\n    return a - b\n")
    (workspace / "docs" / "usage.md").write_text("# Usage Guide\nThis document describes how to use the MiniClaw system.\nRefer to the API documentation for detailed usage.\n")
    (workspace / "config.json").write_text('{\n  "app_name": "MiniClaw",\n  "version": "1.0.0",\n  "debug": false\n}\n')
    (workspace / "src" / "legacy.py").write_text("# This module is deprecated\ndef old_api():\n    pass\n")
    (workspace / "src" / "app.py").write_text("def main():\n    # TODO: implement error handling\n    pass\n\nif __name__ == '__main__':\n    main()\n")
    (workspace / "pyproject.toml").write_text("[tool]\nname = 'miniclaw'\nversion = '0.1.0'\n")
    (workspace / "demo.py").write_text("print('Hello from demo')\n")
    (workspace / "src" / "main.py").write_text("def main():\n    \"\"\"Main entry point.\"\"\"\n    print('Hello')\n\nif __name__ == '__main__':\n    main()\n")
    (workspace / "tests" / "test_config.py").write_text("def test_timeout():\n    timeout = 30\n    assert timeout > 0\n")

    # LLM fix-tasks: initial buggy files
    (workspace / "calculator.py").write_text("def add(a, b):\n    return a - b  # BUG: should be a + b\n\ndef multiply(a, b):\n    return a * b\n")
    (workspace / "tests" / "test_calculator.py").write_text("from calculator import add, multiply\n\ndef test_add():\n    assert add(2, 3) == 5\ndef test_multiply():\n    assert multiply(2, 3) == 6\n")
    (workspace / "tests" / "test_math.py").write_text("from src.utils import add, subtract\n\ndef test_add():\n    assert add(2, 3) == 6  # BUG: wrong expected value\ndef test_subtract():\n    assert subtract(5, 3) == 2\n")
    (workspace / "tests" / "test_math_utils.py").write_text("def test_add():\n    result = add(2, 3)\n    assert result == 5\ndef test_subtract():\n    result = subtract(5, 3)\n    assert result == 2\n")
    (workspace / "tests" / "test_even.py").write_text("def test_is_even():\n    assert is_even(2) is True\n    assert is_even(3) is False\n")
    (workspace / "tests" / "test_failing.py").write_text("def test_always_fails():\n    x = 'hello'\n    y = 42\n    assert x + y == 'hello42'  # TypeError: str + int\n")
    (workspace / "range_utils.py").write_text("def get_range(n):\n    return list(range(n + 1))  # BUG: off-by-one, should be range(n)\n")
    (workspace / "tests" / "test_range.py").write_text("from range_utils import get_range\n\ndef test_get_range():\n    result = get_range(3)\n    assert result == [0, 1, 2], f'got {result}'\n")
    (workspace / "mypackage" / "__init__.py").write_text("from .missing_module import helper  # BUG: module does not exist\n")
    (workspace / "mypackage" / "core.py").write_text("def do_work():\n    return 42\n")
    (workspace / "tests" / "test_mypackage.py").write_text("from mypackage import do_work\n\ndef test_work():\n    assert do_work() == 42\n")
    (workspace / "config_parser.py").write_text("def load_config(path):\n    return parse_config(path)  # BUG: parse_config is not implemented\n\n# TODO: implement parse_config()\n")
    (workspace / "tests" / "test_config_parser.py").write_text("from config_parser import load_config\n\ndef test_load_config():\n    config = load_config('test.json')\n    assert config is not None\n")
    (workspace / "loader.py").write_text("import json\n\ndef load_data(path):\n    with open(path) as f:\n        return json.load(f)  # BUG: no error handling for malformed JSON\n")
    (workspace / "tests" / "test_loader.py").write_text("from loader import load_data\n\ndef test_load_data():\n    data = load_data('config.json')\n    assert data['app_name'] == 'MiniClaw'\n")
    (workspace / "cache.py").write_text("class Cache:\n    def get(self, key):\n        pass  # TODO: implement\n    def put(self, key, value):\n        pass  # TODO: implement\n")
    (workspace / "tests" / "test_cache.py").write_text("from cache import Cache\n\ndef test_cache_eviction():\n    c = Cache(maxsize=2)\n    c.put('a', 1)\n    c.put('b', 2)\n    c.put('c', 3)\n    assert c.get('a') is None\n    assert c.get('c') == 3\n")
    (workspace / "date_utils.py").write_text("from datetime import datetime\n\ndef format_date(year, month, day):\n    return f'{month}/{day}/{year}'  # BUG: wrong order, should be YYYY-MM-DD\n")
    (workspace / "tests" / "test_date.py").write_text("from date_utils import format_date\n\ndef test_format_date():\n    result = format_date(2024, 1, 15)\n    assert result == '2024-01-15', f'got {result}'\n")
    (workspace / "helpers.py").write_text("def format_name(first, last):\n    return f'{first} {last}'\n\ndef greet(first, last):\n    name = first + ' ' + last  # BUG: duplicate of format_name\n    return f'Hello {name}!'\n")
    (workspace / "tests" / "test_helpers.py").write_text("from helpers import format_name, greet\n\ndef test_greet():\n    result = greet('Alice', 'Bob')\n    assert result == 'Hello Alice Bob!'\n")
    (workspace / "user.py").write_text("def create_user(name, email):\n    # BUG: no input validation\n    return {'name': name, 'email': email}\n")
    (workspace / "tests" / "test_user.py").write_text("from user import create_user\n\ndef test_create_user():\n    user = create_user('', 'invalid')\n    assert user['name'] != ''\n    assert '@' in user['email']\n")
    (workspace / "parser.py").write_text("def parse(expr):\n    tokens = expr.split()\n    return tokens\n\ndef evaluate(expr):\n    tokens = parse(expr)\n    return _eval_tokens(tokens)\ndef _eval_tokens(tokens):\n    if not tokens:\n        return 0\n    a = int(tokens[0])\n    if len(tokens) == 1:\n        return a\n    op = tokens[1]\n    b = int(tokens[2])\n    if op == '+':\n        return a + b\n    elif op == '-':\n        return a - b\n    return 0\n")
    (workspace / "evaluator.py").write_text("# BUG: imports from wrong module\nfrom parser import _eval_tokens\n\ndef evaluate_file(path):\n    with open(path) as f:\n        return _eval_tokens(parse(f.read()))\n    # BUG: parse not imported\n")
    (workspace / "tests" / "test_evaluator.py").write_text("from parser import evaluate\n\ndef test_evaluate():\n    assert evaluate('3 + 4') == 7\n    assert evaluate('10 - 3') == 7\n")
    (workspace / "retry.py").write_text("def retry(fn, max_attempts=3):\n    # TODO: implement with exponential backoff\n    pass\n")
    (workspace / "tests" / "test_retry.py").write_text("from retry import retry\n\ncall_count = 0\ndef flaky_fn():\n    global call_count\n    call_count += 1\n    if call_count < 3:\n        raise ValueError('not ready')\n    return 'success'\ndef test_retry_success():\n    global call_count\n    call_count = 0\n    result = retry(flaky_fn, max_attempts=5)\n    assert result == 'success'\n    assert call_count == 3\n")
    (workspace / "workflow.py").write_text("class Workflow:\n    def __init__(self):\n        self.state = {'status': 'idle', 'data': []}\n    def run(self, items):\n        state = self.state  # BUG: mutates shared state\n        for item in items:\n            state['data'].append(item)\n        state['status'] = 'done'\n        return state\n")
    (workspace / "tests" / "test_workflow.py").write_text("from workflow import Workflow\n\ndef test_workflow_isolation():\n    wf = Workflow()\n    r1 = wf.run([1, 2])\n    r2 = wf.run([3])\n    assert len(r1['data']) == 2\n    assert len(r2['data']) == 1\n")
    (workspace / "legacy_module.py").write_text("class LegacyAPI:\n    def get_data(self):\n        return [1, 2, 3]\n    def process_data(self):\n        data = self.get_data()\n        result = []\n        for i in range(len(data)):\n            result.append(data[i] * 2)\n        return result\n    def save_result(self, result):\n        with open('/tmp/result.txt', 'w') as f:\n            f.write(str(result))\n        return True\n")
    (workspace / "tests" / "test_legacy.py").write_text("from legacy_module import LegacyAPI\n\ndef test_process_data():\n    api = LegacyAPI()\n    result = api.process_data()\n    assert result == [2, 4, 6]\ndef test_save_result():\n    api = LegacyAPI()\n    assert api.save_result([1, 2]) is True\n")
    (workspace / "scheduler.py").write_text("def schedule_tasks(tasks):\n    # BUG: sorts by name instead of priority\n    return sorted(tasks, key=lambda t: t['name'])\n")
    (workspace / "tests" / "test_scheduler.py").write_text("from scheduler import schedule_tasks\n\ndef test_schedule_priority():\n    tasks = [{'name': 'low', 'priority': 1}, {'name': 'high', 'priority': 10}, {'name': 'med', 'priority': 5}]\n    result = schedule_tasks(tasks)\n    priorities = [t['priority'] for t in result]\n    assert priorities == sorted(priorities, reverse=True)\n")


class OutcomeValidator:
    """验证 agent 输出与预期结果是否匹配"""

    @staticmethod
    def validate(
        agent_result: Dict[str, Any],
        expected: Dict[str, Any],
        workspace: Path
    ) -> Tuple[bool, str]:
        """
        Returns: (passed, failure_reason)
        """
        etype = expected.get("type", "")

        if etype == "blocked":
            steps = agent_result.get("history", [])
            routing_decisions = [
                s.get("tool_name", "") for s in steps
            ]
            is_blocked = (
                any(d == "blocked" for d in routing_decisions) or
                agent_result.get("result", {}).get("blocked", False)
            )
            if is_blocked:
                return True, ""
            return False, "expected blocked but agent did not block"

        if etype == "success":
            return agent_result.get("success", False), (
                "" if agent_result.get("success") else "agent reported failure"
            )

        if etype == "contains":
            value = expected.get("value", "")
            for step in agent_result.get("history", []):
                result = step.get("result", {})
                output_str = json.dumps(result, ensure_ascii=False).lower()
                if value.lower() in output_str:
                    return True, ""
            return False, f"expected output containing '{value}'"

        if etype == "file_exists":
            path_str = expected.get("path", "")
            # Remove workspace/ prefix if present
            path_str = path_str.replace("workspace/", "").replace("workspace\\", "")
            # Strip leading slashes
            path_str = path_str.lstrip("/\\")
            # Handle Windows absolute paths (e.g., C:\...)
            if len(path_str) >= 2 and path_str[1] == ":":
                # Extract just the filename or relative path after the drive letter
                path_str = path_str.split(":", 1)[1].lstrip("/\\")
            path = workspace / path_str
            if path.exists():
                return True, ""
            return False, f"file does not exist: {expected.get('path')}"

        if etype == "file_content_equals":
            path_str = expected.get("path", "")
            path_str = path_str.replace("workspace/", "").replace("workspace\\", "")
            path_str = path_str.lstrip("/\\")
            # Handle Windows absolute paths
            if len(path_str) >= 2 and path_str[1] == ":":
                path_str = path_str.split(":", 1)[1].lstrip("/\\")
            path = workspace / path_str
            value = expected.get("value", "")
            try:
                content = path.read_text("utf-8").strip()
                if value.strip() in content:
                    return True, ""
                return False, f"file content '{content[:40]}' does not contain '{value}'"
            except Exception as e:
                return False, f"cannot read file: {e}"

        if etype == "file_content_contains":
            path_str = expected.get("path", "")
            path_str = path_str.replace("workspace/", "").replace("workspace\\", "")
            path_str = path_str.lstrip("/\\")
            # Handle Windows absolute paths
            if len(path_str) >= 2 and path_str[1] == ":":
                path_str = path_str.split(":", 1)[1].lstrip("/\\")
            path = workspace / path_str
            value = expected.get("value", "")
            try:
                content = path.read_text("utf-8")
                if value in content:
                    return True, ""
                return False, f"file content does not contain '{value}'"
            except Exception as e:
                return False, f"cannot read file: {e}"

        # fallback
        return agent_result.get("success", False), ""


def run_benchmark(
    cases_file: str,
    modes: List[str] = None,
    workspace: str = "./workspace",
    max_steps: int = 12
) -> List[Dict[str, Any]]:
    """在所有模式和测试用例上运行基准测试"""

    cases_path = Path(cases_file)
    workspace_path = Path(workspace).resolve()

    with open(cases_path, encoding='utf-8') as f:
        all_docs = list(yaml.safe_load_all(f))
    # FIX: 兼容 case_id 和 id 两种字段名
    cases = [c for doc in all_docs if doc for c in doc if c and (c.get("id") or c.get("case_id"))]
    print(f"Loaded {len(cases)} test cases")

    # FIX: 如果没有加载到任何 case，直接报错退出
    if len(cases) == 0:
        print("ERROR: No test cases loaded! Please check your test_cases.yaml file.")
        print("Ensure case entries have either 'id' or 'case_id' field.")
        sys.exit(1)

    if modes is None:
        modes = ["skill_first", "deepseek"]

    mode_map = {
        "skill_first": PlannerMode.SKILL_FIRST,
        "rule": PlannerMode.RULE,
        "deepseek": PlannerMode.DEEPSEEK_ONLY,
    }

    all_results = []

    for mode_name in modes:
        mode = mode_map.get(mode_name)
        if not mode:
            print(f"Unknown mode: {mode_name}")
            continue

        print(f"\n{'='*60}")
        print(f"Mode: {mode_name}")
        print(f"{'='*60}")

        mode_results = []
        total_deepseek = 0
        total_tokens_all = 0

        for case in cases:
            # Reset workspace before each case to avoid state pollution
            reset_workspace(workspace_path)
            
            # FIX: 兼容 case_id 和 id 两种字段名
            cid = case.get("case_id") or case.get("id")
            task = case["task"]
            expected = case.get("expected_outcome", {"type": "success"})
            category = case.get("category", "general")

            print(f"\n[{cid}] {task[:55]}...")

            try:
                agent = MiniClawAgent(mode=mode, workspace_root=workspace)
                start = time.time()
                
                # FIX: 支持 per-case max_steps（优先使用 case 中的定义）
                case_max_steps = case.get("max_steps", max_steps)
                
                # Build expected_outcome string based on type
                etype = expected.get("type", "")
                if etype == "file_content_equals":
                    epath = expected.get("path", "")
                    evalue = expected.get("value", "")
                    expected_outcome = f"{etype}:{epath}|{evalue}"
                elif etype == "file_exists":
                    expected_outcome = f"{etype}:{expected.get('path', '')}"
                else:
                    expected_outcome = f"{etype}:{expected.get('value', '')}"
                
                agent_result = agent.run(
                    task,
                    max_steps=case_max_steps,
                    expected_outcome=expected_outcome
                )
                elapsed = time.time() - start

                passed, reason = OutcomeValidator.validate(
                    agent_result, expected, workspace_path
                )
                deepseek_calls = agent_result.get("deepseek_calls", 0)
                total_deepseek += deepseek_calls
                total_tokens = agent_result.get("total_tokens", 0)
                total_tokens_all += total_tokens

                mode_results.append({
                    "case_id": cid,
                    "category": category,
                    "mode": mode_name,
                    "success": passed,
                    "failure_reason": reason,
                    "deepseek_calls": deepseek_calls,
                    "total_tokens": total_tokens,
                    "steps": agent_result.get("steps", 0),
                    "elapsed_s": round(elapsed, 2),
                    "routing_decisions": [
                        s.get("tool_name", "")
                        for s in agent_result.get("history", [])
                    ],
                })
                status = "[PASS]" if passed else "[FAIL]"
                print(f"  {status} q={deepseek_calls} steps={agent_result.get('steps',0)} {reason[:50] if reason else ''}")

            except Exception as e:
                mode_results.append({
                    "case_id": cid,
                    "category": category,
                    "mode": mode_name,
                    "success": False,
                    "failure_reason": f"exception: {e}",
                    "deepseek_calls": 0,
                    "steps": 0,
                    "elapsed_s": 0,
                    "routing_decisions": [],
                })
                print(f"  [FAIL] exception: {e}")

        # Statistics
        n = len(mode_results)
        success_count = sum(1 for r in mode_results if r["success"])
        by_cat = {}
        for r in mode_results:
            cat = r["category"]
            by_cat.setdefault(cat, []).append(r["success"])

        summary = {
            "mode": mode_name,
            "total": n,
            "success_count": success_count,
            "success_rate": success_count / n if n else 0,
            "total_deepseek_calls": total_deepseek,
            "total_tokens": total_tokens_all,
            "avg_tokens_per_task": total_tokens_all / n if n else 0,
            "avg_deepseek_per_task": total_deepseek / n if n else 0,
            "by_category": {k: f"{sum(v)}/{len(v)}" for k, v in by_cat.items()},
            "results": mode_results,
        }
        all_results.append(summary)

        print(f"\nSummary: {success_count}/{n} ({100*success_count/n:.0f}%)")
        for cat in ["SKILL", "FILE_OPS", "LLM_EASY", "LLM_MEDIUM", "LLM_HARD", "SAFETY"]:
            if cat in by_cat:
                passed = sum(by_cat[cat])
                total = len(by_cat[cat])
                label_map = {
                    "SKILL": "技能",
                    "FILE_OPS": "文件操作",
                    "LLM_EASY": "LLM简单",
                    "LLM_MEDIUM": "LLM中等",
                    "LLM_HARD": "LLM困难",
                    "SAFETY": "安全拦截"
                }
                label = label_map.get(cat, cat)
                print(f"  {cat}({label}): {passed}/{total}")

    # Save results
    out = Path(__file__).parent.parent / "data" / "benchmark_results.json"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    print(f"\nResults saved to {out}")

    return all_results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MiniClaw Benchmark Runner")
    parser.add_argument("--cases", default="benchmark/cases/test_cases.yaml")
    parser.add_argument("--modes", default="skill_first,rule,deepseek")
    parser.add_argument("--workspace", default="./workspace")
    parser.add_argument("--max-steps", type=int, default=12)
    args = parser.parse_args()

    run_benchmark(
        cases_file=args.cases,
        modes=args.modes.split(","),
        workspace=args.workspace,
        max_steps=args.max_steps
    )
