# Skill-first Layered Agent Runtime - 架构文档

## 总览

Skill-first分层Agent架构，将MiniClaw定位为**不可绕过的统一执行与安全边界**，DeepSeek作为**按需调用的复杂代码后端**。

## 三层架构

```
┌─────────────────────────────────────────────────────────┐
│  Planner Layer (Skill-first)                            │
│  ┌──────────────────────────────────────────────────┐  │
│  │ 1. Safety Pre-check           -> Blocked          │  │
│  │ 2. Skill Matching              -> Skill execute  │  │
│  │ 3. Rule Fallback               -> Rule execute   │  │
│  │ 4. DeepSeek Upgrade                -> DeepSeek tools     │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│  Executor Layer (MiniClaw)                             │
│  ┌──────────────────────────────────────────────────┐  │
│  │ PreToolUse Hook (Permission Check)               │  │
│  │ Write Operation -> AST Safety Scanner            │  │
│  │ Bash Execution  -> Sandbox                       │  │
│  │ All IO -> Mandatory Safety Check                 │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│  Trace Layer                                           │
│  ┌──────────────────────────────────────────────────┐  │
│  │ SessionStart -> PreToolUse -> PostToolUse       │  │
│  │ -> PostWrite -> PostBash -> SessionEnd          │  │
│  │ 18-dimension metrics                            │  │
│  └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### 1. Planner Layer - Skill-first路由

3种规划模式：

| Mode | Description |
|------|-------------|
| `rule` | 纯规则驱动 |
| `deepseek` | 纯DeepSeek驱动（100%调用） |
| `skill_first` | Skill-first混合模式（推荐） |

**Skill-first路由顺序**：
1. Safety Pre-check -> 拦截危险
2. Skill Matching -> 命中高频Skill
3. Rule Fallback -> 基础工具(ls/read/write/grep/bash)
4. DeepSeek Upgrade -> 复杂任务升级到DeepSeek

### 2. Executor Layer - MiniClaw统一执行

**MiniClaw是唯一落地层，所有IO必须通过它**：

- Write 操作强制通过 `CodeSafetyScanner` 进行AST检查
- Bash 命令强制通过沙箱 + `PermissionChecker` 检查
- 绝对路径逃逸被禁止
- 危险模块 (`os.system`, `subprocess`, `eval`, `exec`) 被拦截

### 3. Trace Layer - 可观测性

**18维度Trace指标**：
- `execution_status` (执行是否成功)
- `outcome_status` (目标是否达成)
- `deepseek_tokens` (真实Token消耗)
- `skill_self_success` (Skill是否自闭环成功)
- `safety_checked` / `safety_violations`
- 等等

**Hook生命周期**：
1. `SessionStart` - 加载规则
2. `PreToolUse` - 权限拦截
3. `PostToolUse` - 记录Trace
4. `PostWrite` - AST扫描回调
5. `PostBash` - 解析pytest结果
6. `SessionEnd` - 生成报告

## Skills - 高频确定性Skill

| Skill | Description |
|-------|-------------|
| `read_file` | 纯读操作 |
| `grep_pattern` | 正则匹配搜索模式 |
| `list_files` | 列出目录文件 |
| `create_script` | 创建脚本文件 |

## Tools

### DeepSeek Tools - 纯文本输出，禁止直接IO

| Tool | Description |
|------|-------------|
| `deepseek_generate` | 代码生成 |
| `deepseek_patch` | 补丁生成 + 安全扫描 |
| `deepseek_explain` | 错误解释 |

### Bash Runner - 沙箱执行

## 目录结构

```
MiniClaw/
├── agent.py                  # 主入口
├── setup_workspace.py        # 工作空间初始化
├── MINICLAW.md              # 项目记忆与规则
├── core/
│   ├── __init__.py
│   ├── planner.py            # 3种路由模式
│   ├── executor.py           # MiniClaw统一执行器
│   ├── safety.py             # AST级CodeSafetyScanner + 权限
│   ├── tracer.py             # Trace/Cost/Metrics (18-dim)
│   └── hooks.py              # 5个生命周期 Hook
├── planner/
│   ├── __init__.py
│   ├── base.py               # Planner基类
│   ├── skill_router.py       # Skill-first路由器
│   ├── rule.py               # Rule回退
│   └── deepseek_client.py        # DeepSeek API客户端（需配置密钥）
├── skills/
│   ├── base.py               # Skill基类
│   ├── read_file.py
│   ├── grep_pattern.py
│   ├── list_files.py
│   └── create_script.py
├── tools/
│   └── deepseek_client.py        # DeepSeek API客户端（需配置密钥）
├── benchmark/
│   ├── runner.py             # 基准测试运行器
│   ├── gen_report.py         # 报告生成器
│   └── cases/
│       └── test_cases.yaml   # 20条测试用例(A/B/C/D)
├── data/
│   ├── benchmark_results.json # 最新基准测试结果
│   └── .miniclaw_traces/     # Trace存储
└── docs/
    ├── architecture.md       # 本文档
    └── eval_report.md        # 评估报告
```

## 使用方式

```bash
# 初始化工作空间
python setup_workspace.py

# 运行基准测试
python benchmark/runner.py --modes skill_first

# 生成评估报告
python benchmark/gen_report.py
```

## Benchmark结果

| Planner | Success | DeepSeek Calls | Token Cost | Safety Block |
|---------|---------|------------|------------|--------------|
| Pure DeepSeek | 100% | 100% | 100% | 100% |
| Skill-first | **100%** | **10%** | **~10%** | 100% |

→ **Token成本降低约90%!**
