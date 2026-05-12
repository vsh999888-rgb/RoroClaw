#!/usr/bin/env python3
"""
验证 DeepSeek API Token 统计功能

用法:
    DEEPSEEK_API_KEY=sk-xxx python scripts/check_token.py

本项目不接受 mock/模拟/估算模式，必须使用真实 DeepSeek API。
"""
import sys
sys.path.insert(0, '.')

from planner.deepseek_client import DeepSeekClient

client = DeepSeekClient()
print('=== DeepSeek Token 统计验证 ===')

result = client.generate('写一个简单的 hello world Python 函数')
print(f'成功: {result.get("success")}')
if result.get('success'):
    print(f'Prompt Token: {result.get("prompt_tokens", 0)}')
    print(f'Completion Token: {result.get("completion_tokens", 0)}')
    print(f'Total Token: {result.get("total_tokens", 0)}')
    print(f'Token来源: {result.get("token_source", "?")}')
else:
    print(f'失败原因: {result.get("reason", "未知")}')
    sys.exit(1)
