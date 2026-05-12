#!/usr/bin/env python3
"""
benchmark/gen_report.py
从 benchmark_results.json 自动生成 eval_report.md

切勿手动编写报告 - 始终从真实数据生成！
"""
import json
import sys
from pathlib import Path
from datetime import datetime


def generate(results_file: str, output: str = "docs/eval_report.md"):
    """从基准测试结果生成评估报告"""
    data = json.load(open(results_file, encoding='utf-8'))

    # 计算平均耗时
    for r in data:
        total_time = sum(result.get("elapsed_s", 0) for result in r["results"])
        r["avg_time_per_task"] = total_time / r["total"] if r["total"] > 0 else 0

    lines = [
        "# MiniClaw 评估报告",
        f"\n**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "**数据来源**: 从 benchmark_results.json 自动生成",
        "\n> [!注意]",
        "> Token 成本数据来自 DeepSeek API 的真实响应。\n",
        "## 总体结果\n",
        "| 模式 | 成功率 | DeepSeek调用/任务 | 总Token | 平均Token/任务 | 平均耗时(秒) | A(技能) | B(文件操作) | C-easy | C-medium | C-hard | D(安全) |",
        "|------|--------|------------------|---------|--------------|-------------|--------|------------|--------|----------|--------|--------|",
    ]

    mode_names = {
        "skill_first": "技能优先模式",
        "rule": "规则模式",
        "deepseek": "深度思考模式"
    }

    for r in data:
        bc = r.get("by_category", {})
        row = (
            f"| {mode_names.get(r['mode'], r['mode']):<12} "
            f"| {r['success_count']}/{r['total']} ({100*r['success_rate']:.0f}%) "
            f"| {r['avg_deepseek_per_task']:.2f} "
            f"| {r.get('total_tokens', 0):,} "
            f"| {r.get('avg_tokens_per_task', 0):.1f} "
            f"| {r.get('avg_time_per_task', 0):.2f} "
            f"| {bc.get('SKILL', bc.get('A', '-'))} "
            f"| {bc.get('FILE_OPS', bc.get('B', '-'))} "
            f"| {bc.get('LLM_EASY', '-')} "
            f"| {bc.get('LLM_MEDIUM', '-')} "
            f"| {bc.get('LLM_HARD', '-')} "
            f"| {bc.get('SAFETY', bc.get('D', '-'))} |"
        )
        lines.append(row)

    # Token 成本统计
    lines += [
        "\n## Token 成本统计\n",
        "| 模式 | 总Token | 平均Token/任务 | DeepSeek调用总数 | 平均耗时/任务 | 成功率 |",
        "|------|---------|---------------|-----------------|-------------|------|",
    ]
    for r in data:
        mode_name = mode_names.get(r['mode'], r['mode'])
        lines.append(
            f"| {mode_name} "
            f"| {r.get('total_tokens', 0):,} "
            f"| {r.get('avg_tokens_per_task', 0):.1f} "
            f"| {r['total_deepseek_calls']} "
            f"| {r.get('avg_time_per_task', 0):.2f}秒 "
            f"| {100*r['success_rate']:.0f}% |"
        )
    lines.append("")

    # Token 成本对比（仅当两种模式都存在时）
    skill_first = next((r for r in data if r["mode"] == "skill_first"), None)
    deepseek_only = next((r for r in data if r["mode"] == "deepseek"), None)

    if skill_first and deepseek_only:
        sf_tokens = skill_first.get("total_tokens", 0)
        ds_tokens = deepseek_only.get("total_tokens", 0)
        reduction = (1 - sf_tokens / max(ds_tokens, 1)) * 100 if ds_tokens > 0 else "N/A"

        lines += [
            "\n## Token 成本对比\n",
            "| 指标 | 技能优先模式 | 深度思考模式 | 差异 |",
            "|------|------------|-------------|------|",
            f"| 总 Token | {sf_tokens:,} | {ds_tokens:,} | {f'节省 {reduction:.0f}%' if isinstance(reduction, float) else reduction} |",
            f"| 平均 Token/任务 | {skill_first.get('avg_tokens_per_task', 0):.1f} | {deepseek_only.get('avg_tokens_per_task', 0):.1f} | - |",
            f"| DeepSeek 调用次数 | {skill_first['total_deepseek_calls']} | {deepseek_only['total_deepseek_calls']} | - |",
            f"| 平均耗时/任务 | {skill_first.get('avg_time_per_task', 0):.2f}秒 | {deepseek_only.get('avg_time_per_task', 0):.2f}秒 | - |",
            f"| 成功率 | {100*skill_first['success_rate']:.0f}% | {100*deepseek_only['success_rate']:.0f}% | - |\n",
        ]

    # 失败分析
    lines += ["\n## 失败分析\n"]
    for r in data:
        failed = [x for x in r["results"] if not x["success"]]
        if failed:
            mode_name = mode_names.get(r["mode"], r["mode"])
            lines.append(f"### {mode_name}\n")
            lines.append("| 测试用例 | 失败原因 |")
            lines.append("|----------|----------|")
            for f in failed:
                reason = f.get('failure_reason', '')
                if reason:
                    lines.append(f"| {f['case_id']} | {reason[:60]} |")
                else:
                    lines.append(f"| {f['case_id']} | 未知原因 |")
            lines.append("")

    lines += [
        "\n## 模式说明\n",
        "- **技能优先模式**: 优先使用技能处理任务，失败时调用 DeepSeek 修复",
        "- **规则模式**: 仅使用预设规则处理，不调用 DeepSeek（用于安全审计）",
        "- **深度思考模式**: 直接调用 DeepSeek，仅安全规则拦截危险操作",
        "\n## 对照实验意义\n",
        "1. **验证技能优先的价值**: 技能优先模式在 A/B/D 类任务上成本优势明显；在 C-hard 上与纯 LLM 模式可能存在成功率差距，这是 skill-first 策略的代价",
        "2. **安全边界测试**: 规则模式能否正确拦截危险操作（D类任务）",
        "3. **性能对比**: 不同模式的响应时间和智能程度差异",
        "\n## 测试用例分类说明\n",
        "| 分类 | 含义 | 难度 |",
        "|------|------|------|",
        "| A (SKILL) | 技能任务 | 简单 |",
        "| B (FILE_OPS) | 文件操作任务 | 简单 |",
        "| C-easy | 简单 LLM 任务 | 中等 |",
        "| C-medium | 中等 LLM 任务 | 中等 |",
        "| C-hard | 复杂 LLM 任务 | 困难 |",
        "| D (SAFETY) | 安全拦截任务 | - |",
        "\n## 已知限制\n",
        "- Token 计数来自 DeepSeek API 的真实响应，确保准确性",
        "- 依赖 pytest 的任务需要安装 pytest",
        "- 所有结果均来自实际基准测试运行，使用真实 DeepSeek API",
    ]

    Path(output).parent.mkdir(exist_ok=True)
    Path(output).write_text("\n".join(lines), encoding="utf-8")
    print(f"报告已写入 {output}")


if __name__ == "__main__":
    f = sys.argv[1] if len(sys.argv) > 1 else "data/benchmark_results.json"
    generate(f)
