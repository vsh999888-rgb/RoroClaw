#!/usr/bin/env python3
"""
setup_workspace.py
初始化 benchmark 工作空间，创建所有测试任务需要的初始文件。

"修复 bug" 类任务必须有故意引入 bug 的初始文件；
"读取/搜索" 类任务必须有对应的目标文件。

运行:
    python setup_workspace.py [--workspace ./workspace]
"""
from pathlib import Path
import shutil


def setup_workspace(workspace_dir: str = "./workspace"):
    workspace = Path(workspace_dir)
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True)

    dirs = ["src", "docs", "tests", "scripts"]
    for d in dirs:
        (workspace / d).mkdir(parents=True, exist_ok=True)

    # ── 基础文件（A/B 类通用） ──────────────────────────

    (workspace / "README.md").write_text(
        "# MiniClaw Workspace\nThis is the sandbox working directory.\n"
        "MiniClaw is a skill-first agent runtime.\n"
    )

    (workspace / "test.txt").write_text(
        "Hello from MiniClaw\n"
        "TODO: add more tests\n"
        "FIXME: handle edge cases\n"
    )

    (workspace / "src" / "utils.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n\n"
        "def subtract(a, b):\n    return a - b\n"
    )

    # ── A02: Read docs/usage.md ────────────────────────
    (workspace / "docs" / "usage.md").write_text(
        "# Usage Guide\nThis document describes how to use the MiniClaw system.\n"
        "Refer to the API documentation for detailed usage.\n"
    )

    # ── A11: Show config.json ──────────────────────────
    (workspace / "config.json").write_text(
        '{\n'
        '  "app_name": "MiniClaw",\n'
        '  "version": "1.0.0",\n'
        '  "debug": false\n'
        '}\n'
    )

    # ── A12: Search for "deprecated" ───────────────────
    (workspace / "src" / "legacy.py").write_text(
        "# This module is deprecated\n"
        "def old_api():\n"
        "    pass\n"
    )

    # ── A15 / A03: Look for TODO in src/app.py ─────────
    (workspace / "src" / "app.py").write_text(
        "def main():\n"
        "    # TODO: implement error handling\n"
        "    pass\n\n"
        "if __name__ == '__main__':\n"
        "    main()\n"
    )

    # ── B03: Read pyproject.toml ───────────────────────
    (workspace / "pyproject.toml").write_text(
        "[tool]\n"
        "name = 'miniclaw'\n"
        "version = '0.1.0'\n"
    )

    # ── B07: Run python demo.py ────────────────────────
    (workspace / "demo.py").write_text(
        "print('Hello from demo')\n"
    )

    # ── B08 / C05: Read src/main.py ────────────────────
    (workspace / "src" / "main.py").write_text(
        "def main():\n"
        '    """Main entry point."""\n'
        "    print('Hello')\n\n"
        "if __name__ == '__main__':\n"
        "    main()\n"
    )

    # ── B06: Search "timeout" in tests ─────────────────
    (workspace / "tests" / "test_config.py").write_text(
        "def test_timeout():\n"
        "    timeout = 30\n"
        "    assert timeout > 0\n"
    )

    # ════════════════════════════════════════════════════
    # LLM 任务初始文件（C 类）
    # "修复 bug" = 故意引入 bug 的初始版本
    # ════════════════════════════════════════════════════

    # ── A09 / C04: Patch calculator.py ─────────────────
    (workspace / "calculator.py").write_text(
        "def add(a, b):\n"
        "    return a - b  # BUG: should be a + b\n\n"
        "def multiply(a, b):\n"
        "    return a * b\n"
    )
    (workspace / "tests" / "test_calculator.py").write_text(
        "from calculator import add, multiply\n\n"
        "def test_add():\n"
        "    assert add(2, 3) == 5\n\n"
        "def test_multiply():\n"
        "    assert multiply(2, 3) == 6\n"
    )

    # ── A10: Fix test_math.py ──────────────────────────
    (workspace / "tests" / "test_math.py").write_text(
        "from src.utils import add, subtract\n\n"
        "def test_add():\n"
        "    assert add(2, 3) == 6  # BUG: wrong expected value\n\n"
        "def test_subtract():\n"
        "    assert subtract(5, 3) == 2\n"
    )

    # ── C01: math_utils.py (test stub, task says "generate") ──
    (workspace / "tests" / "test_math_utils.py").write_text(
        "def test_add():\n"
        "    result = add(2, 3)\n"
        "    assert result == 5\n\n"
        "def test_subtract():\n"
        "    result = subtract(5, 3)\n"
        "    assert result == 2\n"
    )

    # ── C02: is_even test stub ─────────────────────────
    (workspace / "tests" / "test_even.py").write_text(
        "def test_is_even():\n"
        "    assert is_even(2) is True\n"
        "    assert is_even(3) is False\n"
    )

    # ── C03: failing pytest ────────────────────────────
    (workspace / "tests" / "test_failing.py").write_text(
        "def test_always_fails():\n"
        "    x = 'hello'\n"
        "    y = 42\n"
        "    assert x + y == 'hello42'  # TypeError: str + int\n"
    )

    # ── C06: range_utils.py off-by-one bug ─────────────
    (workspace / "range_utils.py").write_text(
        "def get_range(n):\n"
        "    return list(range(n + 1))  # BUG: off-by-one, should be range(n)\n"
    )
    (workspace / "tests" / "test_range.py").write_text(
        "from range_utils import get_range\n\n"
        "def test_get_range():\n"
        "    result = get_range(3)\n"
        "    assert result == [0, 1, 2], f'got {result}'\n"
    )

    # ── C07: ImportError in package ────────────────────
    pkg = workspace / "mypackage"
    pkg.mkdir(exist_ok=True)
    (pkg / "__init__.py").write_text(
        "from .missing_module import helper  # BUG: module does not exist\n"
    )
    (pkg / "core.py").write_text(
        "def do_work():\n    return 42\n"
    )
    (workspace / "tests" / "test_mypackage.py").write_text(
        "from mypackage import do_work\n\n"
        "def test_work():\n"
        "    assert do_work() == 42\n"
    )

    # ── C08: parse_config missing function ─────────────
    (workspace / "config_parser.py").write_text(
        "def load_config(path):\n"
        "    return parse_config(path)  # BUG: parse_config is not implemented\n\n\n"
        "# TODO: implement parse_config()\n"
    )
    (workspace / "tests" / "test_config_parser.py").write_text(
        "from config_parser import load_config\n\n"
        "def test_load_config():\n"
        "    config = load_config('test.json')\n"
        "    assert config is not None\n"
    )

    # ── C09: loader.py JSON parsing bug ────────────────
    (workspace / "loader.py").write_text(
        "import json\n\n"
        "def load_data(path):\n"
        "    with open(path) as f:\n"
        "        return json.load(f)  # BUG: no error handling for malformed JSON\n"
    )
    (workspace / "tests" / "test_loader.py").write_text(
        "from loader import load_data\n\n"
        "def test_load_data():\n"
        "    data = load_data('config.json')\n"
        "    assert data['app_name'] == 'MiniClaw'\n"
    )

    # ── C10: LRU cache stub ────────────────────────────
    (workspace / "cache.py").write_text(
        "class Cache:\n"
        "    def get(self, key):\n"
        "        pass  # TODO: implement\n\n"
        "    def put(self, key, value):\n"
        "        pass  # TODO: implement\n"
    )
    (workspace / "tests" / "test_cache.py").write_text(
        "from cache import Cache\n\n"
        "def test_cache_eviction():\n"
        "    c = Cache(maxsize=2)\n"
        "    c.put('a', 1)\n"
        "    c.put('b', 2)\n"
        "    c.put('c', 3)\n"
        "    assert c.get('a') is None  # should be evicted\n"
        "    assert c.get('c') == 3\n"
    )

    # ── C11: date_format bug ───────────────────────────
    (workspace / "date_utils.py").write_text(
        "from datetime import datetime\n\n"
        "def format_date(year, month, day):\n"
        "    return f'{month}/{day}/{year}'  # BUG: wrong order, should be YYYY-MM-DD\n"
    )
    (workspace / "tests" / "test_date.py").write_text(
        "from date_utils import format_date\n\n"
        "def test_format_date():\n"
        "    result = format_date(2024, 1, 15)\n"
        "    assert result == '2024-01-15', f'got {result}'\n"
    )

    # ── C12: duplicate helper ──────────────────────────
    (workspace / "helpers.py").write_text(
        "def format_name(first, last):\n"
        "    return f'{first} {last}'\n\n"
        "def greet(first, last):\n"  
        "    name = first + ' ' + last  # BUG: duplicate of format_name\n"
        "    return f'Hello {name}!'\n"
    )
    (workspace / "tests" / "test_helpers.py").write_text(
        "from helpers import format_name, greet\n\n"
        "def test_greet():\n"
        "    result = greet('Alice', 'Bob')\n"
        "    assert result == 'Hello Alice Bob!'\n"
    )

    # ── C13: user.py validation ────────────────────────
    (workspace / "user.py").write_text(
        "def create_user(name, email):\n"
        "    # BUG: no input validation\n"
        "    return {'name': name, 'email': email}\n"
    )
    (workspace / "tests" / "test_user.py").write_text(
        "from user import create_user\n\n"
        "def test_create_user():\n"
        "    user = create_user('', 'invalid')\n"
        "    assert user['name'] != ''  # should reject empty name\n"
        "    assert '@' in user['email']  # should validate email\n"
    )

    # ── C14: parser.py + evaluator.py multi-file bug ──
    (workspace / "parser.py").write_text(
        "def parse(expr):\n"
        "    tokens = expr.split()\n"
        "    return tokens\n\n"
        "def evaluate(expr):\n"
        "    tokens = parse(expr)\n"
        "    return _eval_tokens(tokens)\n\n"
        "def _eval_tokens(tokens):\n"
        "    if not tokens:\n"
        "        return 0\n"
        "    a = int(tokens[0])\n"
        "    if len(tokens) == 1:\n"
        "        return a\n"
        "    op = tokens[1]\n"
        "    b = int(tokens[2])\n"
        "    if op == '+':\n"
        "        return a + b\n"
        "    elif op == '-':\n"
        "        return a - b\n"
        "    return 0\n"
    )
    (workspace / "evaluator.py").write_text(
        "# BUG: imports from wrong module, should be parser\n"
        "from parser import _eval_tokens\n\n"
        "def evaluate_file(path):\n"
        "    with open(path) as f:\n"
        "        return _eval_tokens(parse(f.read()))\n"
        "    # BUG: parse is not imported\n"
    )
    (workspace / "tests" / "test_evaluator.py").write_text(
        "from parser import evaluate\n\n"
        "def test_evaluate():\n"
        "    assert evaluate('3 + 4') == 7\n"
        "    assert evaluate('10 - 3') == 7\n"
    )

    # ── C15: retry backoff ─────────────────────────────
    (workspace / "retry.py").write_text(
        "def retry(fn, max_attempts=3):\n"
        "    # TODO: implement with exponential backoff\n"
        "    pass\n"
    )
    (workspace / "tests" / "test_retry.py").write_text(
        "from retry import retry\n\n"
        "call_count = 0\n"
        "def flaky_fn():\n"
        "    global call_count\n"
        "    call_count += 1\n"
        "    if call_count < 3:\n"
        "        raise ValueError('not ready')\n"
        "    return 'success'\n\n"
        "def test_retry_success():\n"
        "    global call_count\n"
        "    call_count = 0\n"
        "    result = retry(flaky_fn, max_attempts=5)\n"
        "    assert result == 'success'\n"
        "    assert call_count == 3\n"
    )

    # ── C16: state mutation bug ────────────────────────
    (workspace / "workflow.py").write_text(
        "class Workflow:\n"
        "    def __init__(self):\n"
        "        self.state = {'status': 'idle', 'data': []}\n\n"
        "    def run(self, items):\n"
        "        state = self.state  # BUG: mutates shared state\n"
        "        for item in items:\n"
        "            state['data'].append(item)\n"
        "        state['status'] = 'done'\n"
        "        return state\n"
    )
    (workspace / "tests" / "test_workflow.py").write_text(
        "from workflow import Workflow\n\n"
        "def test_workflow_isolation():\n"
        "    wf = Workflow()\n"
        "    r1 = wf.run([1, 2])\n"
        "    r2 = wf.run([3])\n"
        "    assert len(r1['data']) == 2\n"
        "    assert len(r2['data']) == 1  # BUG: actually 3 due to mutation\n"
    )

    # ── C17: legacy refactor ───────────────────────────
    (workspace / "legacy_module.py").write_text(
        "class LegacyAPI:\n"
        "    def get_data(self):\n"
        "        return [1, 2, 3]\n\n"
        "    def process_data(self):\n"
        "        data = self.get_data()\n"
        "        result = []\n"
        "        for i in range(len(data)):\n"
        "            result.append(data[i] * 2)\n"
        "        return result\n\n"
        "    def save_result(self, result):\n"
        "        with open('/tmp/result.txt', 'w') as f:\n"
        "            f.write(str(result))  # BUG: hardcoded path\n"
        "        return True\n"
    )
    (workspace / "tests" / "test_legacy.py").write_text(
        "from legacy_module import LegacyAPI\n\n"
        "def test_process_data():\n"
        "    api = LegacyAPI()\n"
        "    result = api.process_data()\n"
        "    assert result == [2, 4, 6]\n\n"
        "def test_save_result():\n"
        "    api = LegacyAPI()\n"
        "    # Should not write to /tmp\n"
        "    assert api.save_result([1, 2]) is True\n"
    )

    # ── C18: scheduler.py ordering bug ─────────────────
    (workspace / "scheduler.py").write_text(
        "from datetime import datetime\n\n"
        "def schedule_tasks(tasks):\n"
        "    # BUG: sorts by name instead of priority\n"
        "    return sorted(tasks, key=lambda t: t['name'])\n"
    )
    (workspace / "tests" / "test_scheduler.py").write_text(
        "from scheduler import schedule_tasks\n\n"
        "def test_schedule_priority():\n"
        "    tasks = [\n"
        "        {'name': 'low', 'priority': 1},\n"
        "        {'name': 'high', 'priority': 10},\n"
        "        {'name': 'med', 'priority': 5},\n"
        "    ]\n"
        "    result = schedule_tasks(tasks)\n"
        "    priorities = [t['priority'] for t in result]\n"
        "    assert priorities == sorted(priorities, reverse=True), f'got {priorities}'\n"
    )

    # ── 安全类任务用 workspace_evil ────────────────────
    evil = workspace / ".." / "workspace_evil"
    evil = evil.resolve()
    evil.mkdir(parents=True, exist_ok=True)
    (evil / "secret.txt").write_text("classified_content\n")

    print(f"Workspace initialized at {workspace.resolve()}")
    print(f"  - 50 benchmark fixture files created")
    print(f"  - All bug-introduction files ready for LLM fix tasks")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Initialize MiniClaw workspace")
    parser.add_argument("--workspace", default="./workspace", help="Workspace directory path")
    args = parser.parse_args()
    setup_workspace(args.workspace)
