#!/usr/bin/env python3
"""
验证真实 DeepSeek API 调用和代码生成

用法:
    DEEPSEEK_API_KEY=sk-xxx python scripts/check_api_live.py

本项目不接受 mock/模拟/估算模式，必须使用真实 DeepSeek API。
"""
import sys
sys.path.insert(0, '.')

from planner.deepseek_client import DeepSeekClient

client = DeepSeekClient()
print('=== DeepSeek API 实时验证 ===')

print('\n--- 生成完整代码 ---')
result = client.generate('写一个完整的 hello world Python 函数')

if result.get('success'):
    print(f'Token来源: {result.get("token_source", "?")}')
    print(f'Token 使用: {result.get("total_tokens", 0)} (Prompt: {result.get("prompt_tokens", 0)}, Completion: {result.get("completion_tokens", 0)})')
    print('\n--- 生成的完整代码 ---')
    print(result.get("content", ""))
else:
    print(f'调用失败: {result.get("reason", "未知")}')
    sys.exit(1)
