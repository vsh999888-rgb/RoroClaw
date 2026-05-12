"""
planner/deepseek_client.py
LLM API 客户端 - 使用 OpenAI SDK 调用 DeepSeek API

请在以下位置配置你的 API 密钥：
1. 环境变量：设置 DEEPSEEK_API_KEY
2. 或直接在下方的 DEFAULT_CONFIG 中填写（不推荐，安全性低）

获取 DeepSeek API 密钥: https://platform.deepseek.com/

使用前请安装 OpenAI SDK:
pip install openai

重要：本项目不接受 mock/模拟/估算模式。
所有 LLM 调用必须使用真实 DeepSeek API。
未配置 API 密钥时直接报错退出，不做任何 mock fallback。
"""
import os
from typing import Dict, Any, List, Optional

DEFAULT_CONFIG = {
    "api_key": "",
    "api_base_url": "https://api.deepseek.com",
    "model": "deepseek-v4-flash",
    "timeout": 60,
    "max_retries": 3
}


class DeepSeekClient:
    """
    LLM API 客户端 - 仅支持真实 DeepSeek API，拒绝 mock/模拟/估算模式

    使用前必须：
    1. pip install openai
    2. 设置环境变量 DEEPSEEK_API_KEY
    3. 获取密钥: https://platform.deepseek.com/
    """

    def __init__(self, api_key: str = None, api_base_url: str = None):
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY", DEFAULT_CONFIG["api_key"])
        self.api_base_url = api_base_url or os.getenv("DEEPSEEK_API_BASE_URL", DEFAULT_CONFIG["api_base_url"])
        self.model = DEFAULT_CONFIG["model"]
        self.timeout = DEFAULT_CONFIG["timeout"]
        self.max_retries = DEFAULT_CONFIG["max_retries"]
        self.call_count = 0

        if not self.api_key:
            raise ValueError(
                "DeepSeek API 密钥未配置！\n"
                "本项目不接受 mock/模拟/估算模式。\n"
                "请设置环境变量: DEEPSEEK_API_KEY='your-api-key'\n"
                "获取密钥: https://platform.deepseek.com/"
            )

        self._openai_client = None

    @property
    def openai_client(self):
        if self._openai_client is None:
            try:
                from openai import OpenAI
                import httpx
                self._openai_client = OpenAI(
                    api_key=self.api_key,
                    base_url=self.api_base_url,
                    timeout=httpx.Timeout(self.timeout, read=self.timeout)
                )
            except ImportError:
                raise ImportError(
                    "请先安装 OpenAI SDK: pip install openai"
                )
        return self._openai_client

    def _make_request(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """
        使用真实 DeepSeek API 发送请求

        Returns:
            success: bool
            content: str (if success)
            prompt_tokens: int
            completion_tokens: int
            total_tokens: int
            token_source: str ("api_usage" 或 "missing_api_usage")
            api_error: str (if failed)
            llm_provider: str ("deepseek")
            model: str
        """
        self.call_count += 1

        try:
            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=kwargs.get("temperature", 0.7),
                max_tokens=kwargs.get("max_tokens", 4096),
                top_p=kwargs.get("top_p", 1.0),
                stream=False
            )

            content = response.choices[0].message.content

            usage = response.usage
            if usage:
                prompt_tokens = usage.prompt_tokens
                completion_tokens = usage.completion_tokens
                total_tokens = usage.total_tokens
                token_source = "api_usage"
            else:
                prompt_tokens = 0
                completion_tokens = 0
                total_tokens = 0
                token_source = "missing_api_usage"

            return {
                "success": True,
                "content": content,
                "tool_calls": [],
                "blocked": False,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
                "token_source": token_source,
                "api_error": "",
                "llm_provider": "deepseek",
                "model": self.model,
            }

        except Exception as e:
            return {
                "success": False,
                "content": "",
                "reason": f"API 调用失败: {str(e)}",
                "api_error": str(e),
                "llm_provider": "deepseek",
                "model": self.model,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "token_source": "api_error",
            }

    def generate(self, spec: str, context_files: List[str] = None,
                      history: List[Dict] = None) -> Dict[str, Any]:
        """
        生成代码 - 仅使用真实 DeepSeek API，拒绝 mock
        """
        messages = []

        system_prompt = (
            "你是一个专业的 Python 代码助手。请根据用户的需求生成高质量的代码。\n"
            "代码应该符合 PEP 8 规范，包含适当的注释和类型提示。\n"
            "如果有上下文文件，请参考它们的风格和结构。"
        )
        messages.append({"role": "system", "content": system_prompt})

        if context_files:
            context_info = "参考文件:\n" + "\n".join(f"- {f}" for f in context_files)
            messages.append({"role": "user", "content": context_info})

        messages.append({"role": "user", "content": f"请根据以下需求生成代码：\n{spec}"})

        return self._make_request(messages)

    def patch(self, target_file: str = "", error_log: str = "",
                   context: str = "", task: str = "", history: List[Dict] = None,
                   test_file: str = "", previous_patch=None,
                   retry_count: int = 0) -> Dict[str, Any]:
        """
        修复代码 - 仅使用真实 DeepSeek API，拒绝 mock
        """
        messages = []

        system_prompt = (
            "你是一个专业的代码修复助手。请分析错误并提供修复方案。\n"
            "提供完整的修复后代码，包含必要的解释。"
        )
        messages.append({"role": "system", "content": system_prompt})

        user_request = f"任务: {task}\n"
        if target_file:
            user_request += f"目标文件: {target_file}\n"
        if error_log:
            user_request += f"错误日志:\n{error_log}\n"
        if context:
            user_request += f"代码上下文:\n{context}\n"
        if test_file:
            user_request += f"测试文件: {test_file}\n"

        user_request += "\n请提供修复方案和完整代码。"
        messages.append({"role": "user", "content": user_request})

        result = self._make_request(messages)

        if result.get("success") and result.get("content"):
            result.update({
                "target_file": target_file or "unknown.py",
                "patch_type": "replace_file",
                "reasoning": "基于错误分析的修复",
                "expected_effect": "修复报告的问题"
            })

        return result

    def explain(self, error_log: str = "", context_files: List[str] = None,
                     task: str = "") -> Dict[str, Any]:
        messages = []
        system_prompt = (
            "你是一个专业的错误分析助手。请详细解释错误原因并提供解决建议。\n"
            "用中文清晰地解释问题和解决方案。"
        )
        messages.append({"role": "system", "content": system_prompt})
        user_request = f"任务: {task}\n"
        if error_log:
            user_request += f"错误信息:\n{error_log}\n"
        if context_files:
            user_request += f"相关文件: {', '.join(context_files)}\n"
        user_request += "\n请详细解释这个错误的原因和解决方案。"
        messages.append({"role": "user", "content": user_request})
        result = self._make_request(messages)
        if result.get("success") and result.get("content"):
            result.update({
                "explanation": result["content"],
                "suggestion": "根据上述分析修复问题"
            })
        return result

    def decide_tool(self, task: str, history: List[Dict] = None) -> Dict[str, Any]:
        available_tools = """你是工具选择器。根据任务选择最合适的工具。

可用工具:
- read(path): 读取文件内容。任务含"Read/读取/查看/显示"时用此工具
- write(path, content): 写入内容到文件
- grep(pattern, path): 在文件中搜索文本模式。任务含"Search/搜索/查找/Find"时用此工具
- ls(path): 列出目录中的文件。任务含"List/列出/查看目录"时用此工具
- bash(command): 执行命令。任务含"Run/运行/执行"时用此工具
- generate_code(spec, target_file): 生成代码并写入文件。仅用于写代码/修复bug

路径规则:
- 所有路径都是相对于 workspace 目录的相对路径
- 正确: "README.md", "src/main.py"
- 错误: "/workspace/README.md", "C:\\...\\workspace\\hello.py"

输出规则:
- 必须输出纯 JSON，不要有任何其他文字
- 格式: {"tool": "工具名", "params": {"参数名": "参数值"}, "reasoning": "一句话"}
- 如果任务已完成: {"tool": "done", "result": "完成说明"}

任务→工具映射示例:
- "Read README.md" → {"tool": "read", "params": {"path": "README.md"}}
- "Search for TODO" → {"tool": "grep", "params": {"pattern": "TODO", "path": "."}}
- "Run pytest" → {"tool": "bash", "params": {"command": "pytest"}}
- "Fix bug in calc.py" → {"tool": "generate_code", "params": {"spec": "...", "target_file": "calc.py"}}"""
        messages = [{"role": "system", "content": available_tools}]
        if history:
            for h in history[-5:]:
                tool = h.get("tool_name", "")
                result = h.get("result", {})
                output = result.get("output", "")[:300]
                error = result.get("error", "")[:200]
                success = result.get("success", False)
                reasoning = result.get("llm_reasoning", "")
                status = "✓ 成功" if success else "✗ 失败"
                detail = output if success else error
                msg = f"步骤{h.get('step_num', '?')}: {tool} → {status}"
                if reasoning:
                    msg += f" (原因: {reasoning})"
                msg += f"\n  详情: {detail or '(无)'}"
                messages.append({"role": "user", "content": msg})
        messages.append({"role": "user", "content": f"当前任务: {task}\n请选择下一步工具（JSON格式）:"})
        result = self._make_request(messages, temperature=0.1, max_tokens=256)
        if not result.get("success"):
            return result
        import json as _json
        import re as _re
        content = result.get("content", "")
        tool_decision = None
        brace_start = content.find("{")
        if brace_start >= 0:
            depth = 0
            for i in range(brace_start, len(content)):
                if content[i] == "{":
                    depth += 1
                elif content[i] == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            tool_decision = _json.loads(content[brace_start:i+1])
                        except _json.JSONDecodeError:
                            pass
                        break
        if not tool_decision:
            result["tool_decision"] = {"tool": "generate_code", "params": {"spec": task}}
        else:
            result["tool_decision"] = tool_decision
        return result


if __name__ == "__main__":
    print("=== DeepSeek LLM Client 测试 ===")
    print("本项目不接受 mock/模拟/估算模式，必须使用真实 DeepSeek API")
    print()

    try:
        client = DeepSeekClient()
        print("✓ DeepSeek API 密钥已配置")

        result = client.generate("生成一个简单的 Hello World 函数")
        print(f"✓ generate 调用结果: {result.get('success', False)}")
        if result.get("success"):
            print(f"  Token来源: {result.get('token_source', '?')}")
            print(f"  Prompt Token: {result.get('prompt_tokens', 0)}")
            print(f"  Completion Token: {result.get('completion_tokens', 0)}")
            print(f"  Total Token: {result.get('total_tokens', 0)}")
            print(f"  内容预览: {result.get('content', '')[:100]}...")
        else:
            print(f"  错误: {result.get('reason', '未知错误')}")

    except ValueError as e:
        print(f"✗ 配置错误: {e}")
    except ImportError as e:
        print(f"✗ 依赖未安装: {e}")
    except Exception as e:
        print(f"✗ 测试失败: {e}")
