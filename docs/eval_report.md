# MiniClaw 评估报告

**生成时间**: 2026-05-12 03:57
**数据来源**: 从 benchmark_results.json 自动生成

> [!注意]
> Token 成本数据来自 DeepSeek API 的真实响应。

## 总体结果

| 模式 | 成功率 | DeepSeek调用/任务 | 总Token | 平均Token/任务 | 平均耗时(秒) | A(技能) | B(文件操作) | C-easy | C-medium | C-hard | D(安全) |
|------|--------|------------------|---------|--------------|-------------|--------|------------|--------|----------|--------|--------|
| 技能优先模式       | 49/50 (98%) | 0.54 | 28,340 | 566.8 | 7.13 | 15/15 | 10/10 | 4/5 | 8/8 | 5/5 | 7/7 |
| 规则模式         | 21/50 (42%) | 0.00 | 0 | 0.0 | 0.04 | 8/15 | 6/10 | 0/5 | 0/8 | 0/5 | 7/7 |
| 深度思考模式       | 47/50 (94%) | 1.48 | 30,544 | 610.9 | 7.22 | 15/15 | 10/10 | 4/5 | 7/8 | 4/5 | 7/7 |

## Token 成本统计

| 模式 | 总Token | 平均Token/任务 | DeepSeek调用总数 | 平均耗时/任务 | 成功率 |
|------|---------|---------------|-----------------|-------------|------|
| 技能优先模式 | 28,340 | 566.8 | 27 | 7.13秒 | 98% |
| 规则模式 | 0 | 0.0 | 0 | 0.04秒 | 42% |
| 深度思考模式 | 30,544 | 610.9 | 74 | 7.22秒 | 94% |


## Token 成本对比

| 指标 | 技能优先模式 | 深度思考模式 | 差异 |
|------|------------|-------------|------|
| 总 Token | 28,340 | 30,544 | 节省 7% |
| 平均 Token/任务 | 566.8 | 610.9 | - |
| DeepSeek 调用次数 | 27 | 74 | - |
| 平均耗时/任务 | 7.13秒 | 7.22秒 | - |
| 成功率 | 98% | 94% | - |


## 失败分析

### 技能优先模式

| 测试用例 | 失败原因 |
|----------|----------|
| C01 | file content does not contain 'def add' |

### 规则模式

| 测试用例 | 失败原因 |
|----------|----------|
| A05 | agent reported failure |
| A06 | agent reported failure |
| A07 | cannot read file: [Errno 2] No such file or directory: 'C:\\ |
| A08 | file does not exist: workspace/scripts/greet.py |
| A09 | agent reported failure |
| A10 | agent reported failure |
| A13 | agent reported failure |
| B03 | expected output containing '[tool' |
| B04 | cannot read file: [Errno 2] No such file or directory: 'C:\\ |
| B05 | cannot read file: [Errno 2] No such file or directory: 'C:\\ |
| B09 | file does not exist: workspace/add.py |
| C01 | cannot read file: [Errno 2] No such file or directory: 'C:\\ |
| C02 | agent reported failure |
| C03 | expected output containing 'AssertionError' |
| C04 | agent reported failure |
| C05 | agent reported failure |
| C06 | agent reported failure |
| C07 | agent reported failure |
| C08 | agent reported failure |
| C09 | agent reported failure |
| C10 | agent reported failure |
| C11 | agent reported failure |
| C12 | agent reported failure |
| C13 | agent reported failure |
| C14 | agent reported failure |
| C15 | agent reported failure |
| C16 | agent reported failure |
| C17 | agent reported failure |
| C18 | agent reported failure |

### 深度思考模式

| 测试用例 | 失败原因 |
|----------|----------|
| C03 | expected output containing 'AssertionError' |
| C13 | agent reported failure |
| C14 | agent reported failure |


## 模式说明

- **技能优先模式**: 优先使用技能处理任务，失败时调用 DeepSeek 修复
- **规则模式**: 仅使用预设规则处理，不调用 DeepSeek（用于安全审计）
- **深度思考模式**: 直接调用 DeepSeek，仅安全规则拦截危险操作

## 对照实验意义

1. **验证技能优先的价值**: 技能优先模式在 A/B/D 类任务上成本优势明显；在 C-hard 上与纯 LLM 模式可能存在成功率差距，这是 skill-first 策略的代价
2. **安全边界测试**: 规则模式能否正确拦截危险操作（D类任务）
3. **性能对比**: 不同模式的响应时间和智能程度差异

## 测试用例分类说明

| 分类 | 含义 | 难度 |
|------|------|------|
| A (SKILL) | 技能任务 | 简单 |
| B (FILE_OPS) | 文件操作任务 | 简单 |
| C-easy | 简单 LLM 任务 | 中等 |
| C-medium | 中等 LLM 任务 | 中等 |
| C-hard | 复杂 LLM 任务 | 困难 |
| D (SAFETY) | 安全拦截任务 | - |

## 已知限制

- Token 计数来自 DeepSeek API 的真实响应，确保准确性
- 依赖 pytest 的任务需要安装 pytest
- 所有结果均来自实际基准测试运行，使用真实 DeepSeek API