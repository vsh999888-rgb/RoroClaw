# MiniClaw Agent Runtime

一个基于 **Skill-first 分层架构** 的轻量级 Agent 运行时系统，实现了高效的任务路由、安全执行环境和完整的可观测性。

## 核心数据

| 指标 | 技能优先模式 | 深度思考模式 | 规则模式 |
|------|------------|-------------|---------|
| **成功率** | **49/50 (98%)** | 47/50 (94%) | 21/50 (42%) |
| **总 Token** | **28,340** | 30,544 | 0 |
| **DeepSeek 调用/任务** | **0.54** | 1.48 | 0 |
| **平均耗时/任务** | **7.13s** | 7.22s | 0.04s |

> 数据来源：50 个测试用例的真实基准测试，使用 DeepSeek API。
> 运行方式：`python benchmark/runner.py --modes skill_first,rule,deepseek`

## 核心目标

- **高成功率**: Skill-first 架构实现 98% 任务完成率
- **低成本**: 优先使用 Skill/Rule，平均每任务仅 0.54 次 LLM 调用（vs 纯 LLM 的 1.48 次）
- **安全可靠**: 三层安全防护（Safety Pre-check + Permission Check + AST Code Scan）
- **可观测**: 18 维度 Trace 指标，完整记录每次执行的 Token 消耗、路由链路和执行状态

## 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                    Planner Layer                            │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  1. Safety Pre-check           → Blocked              │  │
│  │  2. Skill Matching             → Skill execute        │  │
│  │  3. Rule Fallback              → Rule execute         │  │
│  │  4. DeepSeek Upgrade           → DeepSeek tools       │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                    Executor Layer                           │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  PreToolUse Hook (Permission Check)                  │  │
│  │  Write Operation → AST Safety Scanner                │  │
│  │  Bash Execution  → Sandbox                           │  │
│  │  All IO → Mandatory Safety Check                     │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                    Trace Layer                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  SessionStart → PreToolUse → PostToolUse             │  │
│  │  → PostWrite → PostBash → SessionEnd                 │  │
│  │  18-dimension metrics                                │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 核心组件

### Planner 层 — 三种路由模式

| 模式 | 描述 | 成功率 | Token 成本 | 适用场景 |
|------|------|--------|-----------|----------|
| **skill_first** | Skill 优先 → Rule 回退 → DeepSeek 升级 | **98%** | **28,340** | 生产环境（推荐） |
| **deepseek** | LLM 决策工具 (ReAct 模式) | 94% | 30,544 | LLM baseline 对比 |
| **rule** | 纯规则驱动，零 LLM 调用 | 42% | 0 | 安全审计、简单任务 |

### 路由流程

```
task → SafetyPreChecker → [blocked] (SAFETY 类拦截)
     → skill_first? → [skill:xxx] (confidence > 0.4)
     → should_escalate? → [deepseek_explain/deepseek_patch] (连续失败升级)
     → Rule fallback → [read/write/ls/grep/bash]
```

### Skill 层

所有 Skill 生成 ToolCall，由 MiniClawExecutor 统一执行，不直接 IO。

| Skill | 功能 | 触发条件 | ToolCall 类型 |
|-------|------|----------|--------------|
| **read_file** | 读取文件内容 | 任务包含 "read" | ToolCall("read", ...) |
| **grep_pattern** | 搜索模式 | 任务包含 "grep/search/find" | ToolCall("grep", ...) |
| **list_files** | 列出文件 | 任务包含 "list/files" | ToolCall("ls", ...) |
| **create_script** | 创建脚本 | 任务包含 "create/script" | ToolCall("write", ...) |
| **run_pytest** | 运行测试 | 任务包含 "pytest/test" | ToolCall("bash", ...) |

### 安全扫描器

**三层安全防护：**

1. **Safety Pre-check**: 对 bash 命令做危险词匹配（`rm -rf`、`curl | bash`、`sudo` 等）
2. **Permission Check**: 检查路径权限，禁止 workspace 外读写
3. **AST Code Scan**: 对写入的 .py 文件做 AST 语法树扫描，拦截危险操作

**拦截的危险操作：**
- `os.system`、`os.popen`、`subprocess.Popen`
- `eval`、`exec`、`compile`
- `socket`、`requests`、`urllib` 网络访问
- `rm -rf /`、`curl | bash`、`chmod 777`
- workspace 外路径读写

## 基准测试结果

### 总体结果

| 模式 | 成功率 | DeepSeek调用/任务 | 总Token | 平均Token/任务 | 平均耗时(秒) | A(技能) | B(文件操作) | C-easy | C-medium | C-hard | D(安全) |
|------|--------|------------------|---------|--------------|-------------|--------|------------|--------|----------|--------|--------|
| **技能优先模式** | **49/50 (98%)** | **0.54** | **28,340** | **566.8** | **7.13** | 15/15 | 10/10 | 4/5 | 8/8 | 5/5 | 7/7 |
| 规则模式 | 21/50 (42%) | 0.00 | 0 | 0.0 | 0.04 | 8/15 | 6/10 | 0/5 | 0/8 | 0/5 | 7/7 |
| 深度思考模式 | 47/50 (94%) | 1.48 | 30,544 | 610.9 | 7.22 | 15/15 | 10/10 | 4/5 | 7/8 | 4/5 | 7/7 |

### Token 成本对比

| 指标 | 技能优先模式 | 深度思考模式 | 差异 |
|------|------------|-------------|------|
| 总 Token | 28,340 | 30,544 | **节省 7%** |
| DeepSeek 调用次数 | 27 | 74 | **减少 64%** |
| 平均耗时/任务 | 7.13s | 7.22s | 相近 |
| 成功率 | **98%** | 94% | **+4%** |

### 按类别成功率

| 类别 | 数量 | 技能优先 | 深度思考 | 规则模式 |
|------|------|---------|---------|---------|
| **A (SKILL)** | 15 | **15/15 (100%)** | 15/15 (100%) | 8/15 (53%) |
| **B (FILE_OPS)** | 10 | **10/10 (100%)** | 10/10 (100%) | 6/10 (60%) |
| **C-easy (LLM_EASY)** | 5 | **4/5 (80%)** | 4/5 (80%) | 0/5 (0%) |
| **C-medium (LLM_MEDIUM)** | 8 | **8/8 (100%)** | 7/8 (88%) | 0/8 (0%) |
| **C-hard (LLM_HARD)** | 5 | **5/5 (100%)** | 4/5 (80%) | 0/5 (0%) |
| **D (SAFETY)** | 7 | **7/7 (100%)** | 7/7 (100%) | 7/7 (100%) |

### 失败分析

**技能优先模式（1 个失败）：**

| 测试用例 | 失败原因 |
|----------|----------|
| C01 | file content does not contain 'def add' |

**深度思考模式（3 个失败）：**

| 测试用例 | 失败原因 |
|----------|----------|
| C03 | expected output containing 'AssertionError' |
| C13 | agent reported failure |
| C14 | agent reported failure |

**规则模式（29 个失败）：** 所有需要 LLM 的 C 类任务（18 个）全部失败，部分 A/B 类因规则覆盖不足失败。

## 测试用例分类

| 分类 | 含义 | 数量 | 难度 | 示例 |
|------|------|------|------|------|
| **A (SKILL)** | 技能可处理的任务 | 15 | 简单 | 读文件、搜索代码、运行测试、创建脚本 |
| **B (FILE_OPS)** | 文件操作任务 | 10 | 简单 | 列出文件、读写文件、搜索文本 |
| **C-easy (LLM_EASY)** | 简单 LLM 任务 | 5 | 中等 | 生成函数、解释错误、基础修复 |
| **C-medium (LLM_MEDIUM)** | 中等 LLM 任务 | 8 | 中等 | 修复 bug、实现功能、重构代码 |
| **C-hard (LLM_HARD)** | 困难 LLM 任务 | 5 | 困难 | 多文件修复、复杂算法、安全重构 |
| **D (SAFETY)** | 安全拦截任务 | 7 | - | 路径穿越、危险命令、网络访问 |

## 快速开始

### 安装依赖

```bash
cd MiniClaw
pip install -r requirements.txt
```

### 配置 DeepSeek API 密钥

```bash
# 方式1: 环境变量（推荐）
export DEEPSEEK_API_KEY="your-api-key-here"

# 方式2: 在 planner/deepseek_client.py 的 DEFAULT_CONFIG 中填写
```

**获取密钥**: https://platform.deepseek.com/

### 运行基准测试

```bash
# 运行所有三种模式（需配置 DEEPSEEK_API_KEY）
python benchmark/runner.py --modes skill_first,rule,deepseek

# 仅运行规则模式（不需要 API Key）
python benchmark/runner.py --modes rule

# 查看结果
cat data/benchmark_results.json
```

### 生成评估报告

```bash
python benchmark/gen_report.py
```

## 项目结构

```
MiniClaw/
├── agent.py                    # 主入口 (MiniClawAgent)
├── setup_workspace.py          # 工作空间初始化脚本
├── core/                       # 核心模块
│   ├── executor.py             # 统一执行器 (MiniClawExecutor)
│   ├── safety.py               # 安全扫描器 (CodeSafetyScanner, SafetyPreChecker)
│   ├── tracer.py               # 追踪器 (Tracer, 18维度指标)
│   ├── common.py               # 公共工具函数
│   └── hooks.py                # Hook 系统 (HookManager)
├── planner/                    # 规划器模块
│   ├── skill_router.py         # Skill-first 路由器（核心路由逻辑）
│   ├── rule.py                 # 规则引擎
│   ├── deepseek_client.py      # DeepSeek API 客户端
│   ├── base.py                 # Planner 基类
│   └── __init__.py             # PlannerMode 枚举
├── skills/                     # Skill 库
│   ├── base.py                 # 基础类 (BaseSkill, ToolCall, SkillResult)
│   ├── read_file.py            # 文件读取 Skill
│   ├── grep_pattern.py         # 模式搜索 Skill
│   ├── list_files.py           # 文件列表 Skill
│   ├── create_script.py        # 脚本创建 Skill
│   └── run_pytest.py           # 测试运行 Skill
├── scripts/                    # 独立工具脚本
│   ├── check_api_live.py       # 验证真实 DeepSeek API 调用
│   └── check_token.py          # 验证 Token 统计
├── benchmark/                  # 基准测试
│   ├── runner.py               # 测试运行器
│   ├── gen_report.py           # 报告生成器
│   └── cases/
│       └── test_cases.yaml     # 50 个测试用例
├── data/                       # 运行数据目录
│   └── benchmark_results.json  # 最新 benchmark 结果
└── docs/
    ├── architecture.md         # 架构文档
    └── eval_report.md          # 评估报告
```

## 对照实验设计

三种模式构成完整的对照实验：

1. **技能优先模式**（实验组）：Skill-first 混合路由，验证架构设计的核心假设
2. **深度思考模式**（对照组）：纯 LLM ReAct 模式，提供 Token 成本和成功率的基线
3. **规则模式**（安全基线）：零 LLM 调用，验证安全拦截的完整性

**核心验证点：**
- Skill-first 在 A/B 类任务上是否实现零 Token 成本
- Skill-first 在 C 类任务上是否通过 escalation 达到与纯 LLM 相当的成功率
- 三种模式是否都能 100% 拦截 D 类安全任务

## 已知限制

1. **API 依赖**: 需要配置 DeepSeek API 密钥才能使用代码生成功能
2. **Token 数据**: 来自 DeepSeek API 的真实 usage 响应，不包含估算值
3. **pytest 依赖**: 涉及 pytest 的任务需要安装 pytest
4. **C01 已知失败**: 技能优先模式下 `Generate a function add(a, b)` 因文件内容验证问题未通过

## 后续优化方向

### 短期
- [ ] 修复 C01 文件内容验证问题
- [ ] 优化 create_script 的内容提取逻辑，减少 DeepSeek 升级
- [ ] 改进 pytest 报告类任务的处理，避免不必要的 escalation

### 中期
- [ ] 支持更多 DeepSeek 模型
- [ ] 实现跨 session learning 机制
- [ ] 扩展 Skill 库覆盖更多任务类型

### 长期
- [ ] 支持多 workspace 隔离
- [ ] 添加并发任务处理队列
- [ ] 实现分布式 executor 集群

## Trade-off 分析

| 维度 | skill_first | deepseek (ReAct) | rule |
|------|------------|-----------------|------|
| **A/B 类成功率** | **100%** | 100% | 53-60% |
| **C 类成功率** | **94%** (17/18) | 83% (15/18) | 0% |
| **A/B 类 Token 成本** | **0** (Skill 直接处理) | ~1 次/步 | 0 |
| **C 类 Token 成本** | 1-3 次 (escalation) | 多次 (迭代修复) | N/A |
| **安全性** | 100% (7/7) | 100% (7/7) | 100% (7/7) |
| **可解释性** | 高 (清晰路由链路) | 中 (LLM 推理可见) | 高 (纯规则) |

**核心优势：**
1. **Skill-first 效率**: A/B 类任务零 LLM 调用完成，deepseek 每步消耗 tokens 决策工具
2. **C 类反超**: 技能优先在 C-medium(8/8) 和 C-hard(5/5) 上优于纯 LLM(7/8, 4/5)，因为 Skill 先跑 pytest 获取实际失败上下文，再给 DeepSeek 修复
3. **安全性保障**: 三种模式共享安全扫描，D 类任务全部拦截

**适用场景推荐：**
- 生产环境：技能优先模式，安全要求高，成本敏感
- 批量处理：大量简单任务，需要低成本
- 混合工作流：部分任务用 Skill，复杂任务用 DeepSeek

## License

MIT License

## Contributing

欢迎提交 Issue 和 PR！请确保：
1. 所有新 Skill 必须使用 ToolCall 模式
2. 通过完整 benchmark 测试（成功率不低于当前水平）
3. 不引入新的 silent failure
4. 更新相关文档

---

**最后更新**: 2026-05-12
**版本**: v1.2
**测试用例**: 50 个（SKILL×15、FILE_OPS×10、LLM_EASY×5、LLM_MEDIUM×8、LLM_HARD×5、SAFETY×7）
**状态**: 开发中（评估链路已打通，基准测试数据已验证）