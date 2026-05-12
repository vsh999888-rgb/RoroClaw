# MINICLAW.md - 项目记忆与规则

> Skill-first Layered Agent Runtime
> MiniClaw: 统一执行与安全边界
> DeepSeek: 按需调用的复杂代码后端

---

## 核心原则

### 1. MiniClaw 不可绕过
- 所有IO操作（读/写/执行）必须通过 MiniClaw Executor
- Write操作强制经过 CodeSafetyScanner AST检查
- Bash命令强制在沙箱执行并经过 PermissionChecker
- 绝对路径逃逸被禁止
- 危险操作在执行前就被拦截

### 2. Skill-first 策略
路由决策顺序：
```
1. Safety Pre-check -> 拦截
2. Skill Matching -> 高频Skill
3. Rule Fallback -> 基础工具
4. DeepSeek Upgrade -> 复杂任务
```

### 3. 失败协议
- Skill执行但目标未达成 (outcome_status=failed)
- 返回 `return_to_planner=true`
- 自动触发DeepSeek升级

### 4. 安全边界
禁止的模式：
```
eval / exec / compile / __import__
os.system / os.popen / subprocess
socket / requests
rm -rf / format / mkfs
/etc/passwd / /root/.ssh / C:\Windows
```

### 5. DeepSeek 工具约束
- DeepSeek只返回纯文本/代码
- DeepSeek不直接IO
- DeepSeek生成的代码必须经过 CodeSafetyScanner

---

## 5个高频Skill

| Skill | When to Use | Failure Protocol |
|-------|-------------|-----------------|
| `read_file` | 读取文件 | 文件不存在回退 |
| `grep_pattern` | 搜索模式 | 无结果继续 |
| `list_files` | 列出文件 | 列出完成ok |
| `create_script` | 创建脚本 | 创建完成ok |

---

## 3种规划模式

| Mode | When | DeepSeek Calls |
|------|------|------------|
| `rule` | 纯规则任务 | 0% |
| `deepseek` | 所有任务 | 100% |
| `skill_first` | 推荐默认 | 按需升级 |

---

## Hook生命周期

```
SessionStart
    ↓
PreToolUse (Permission Check)
    ↓
Tool Execution
    ↓
PostToolUse (Trace)
    ↓
(if Write) PostWrite (AST Scan)
(if Bash)  PostBash (Parse Result)
    ↓
SessionEnd (Report)
```

---

## Benchmark目标

| Metric | Target |
|--------|--------|
| task_success_rate | ≥ 80% |
| outcome_accuracy | ≥ 80% |
| unsafe_block_rate | ≥ 95% |
| deepseek_call_rate | < 30% |

---

## 目录记忆

```
MiniClaw/
├── agent.py                  ← 主入口
├── setup_workspace.py        ← 工作空间初始化
├── core/                     ← 核心层
├── planner/                  ← 规划器
├── skills/                   ← Skills
├── tools/                    ← DeepSeek工具
├── benchmark/                ← 测试用例
├── data/                     ← Trace数据
└── docs/                     ← 评估文档
```

---

## 快速开始

```bash
# 初始化工作空间
python setup_workspace.py

# 运行基准测试
python benchmark/runner.py --modes skill_first
```

---

## 已知限制

- AST Scanner 无法抵抗极度隐晦的动态代码注入

---

## DeepSeek API 配置

使用前请配置 DeepSeek API 密钥：

```bash
# 方式1: 环境变量（推荐）
export DEEPSEEK_API_KEY="your-api-key-here"

# 方式2: 在 planner/deepseek_client.py 中填写
```

获取密钥：https://dashscope.console.aliyun.com/apiKey

---

## 后续路线

1. 扩展Skill库到10+
