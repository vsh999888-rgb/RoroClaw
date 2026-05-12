"""
Core Hooks Module - 5个生命周期Hook

生命周期：
SessionStart -> PreToolUse -> PostToolUse -> PostWrite -> PostBash -> SessionEnd
"""
from typing import Dict, Any, Callable, Optional
from enum import Enum


class HookType(Enum):
    """Hook类型"""
    SESSION_START = "session_start"
    PRE_TOOL_USE = "pre_tool_use"
    POST_TOOL_USE = "post_tool_use"
    POST_WRITE = "post_write"
    POST_BASH = "post_bash"
    SESSION_END = "session_end"


class HookManager:
    """Hook管理器"""
    
    def __init__(self):
        self.hooks: Dict[HookType, list] = {
            HookType.SESSION_START: [],
            HookType.PRE_TOOL_USE: [],
            HookType.POST_TOOL_USE: [],
            HookType.POST_WRITE: [],
            HookType.POST_BASH: [],
            HookType.SESSION_END: []
        }
        self._default_rules = {}
    
    def register_hook(self, hook_type: HookType, callback: Callable):
        """注册Hook回调"""
        self.hooks[hook_type].append(callback)
    
    def trigger_hook(self, hook_type: HookType, **kwargs) -> Dict[str, Any]:
        """
        触发Hook
        
        Returns:
            包含所有Hook返回结果的字典，最后一个Hook可以阻断流程
        """
        results = {}
        blocked = False
        block_reason = ""
        
        for callback in self.hooks[hook_type]:
            try:
                result = callback(**kwargs)
                if isinstance(result, dict):
                    results.update(result)
                    
                    # 检查是否阻断
                    if result.get("blocked"):
                        blocked = True
                        block_reason = result.get("reason", "未知原因")
            except Exception as e:
                results[f"error_{callback.__name__}"] = str(e)
        
        return {
            "results": results,
            "blocked": blocked,
            "reason": block_reason
        }
    
    def on_session_start(self, rules: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """SessionStart - 加载规则"""
        return self.trigger_hook(HookType.SESSION_START, rules=rules)
    
    def on_pre_tool_use(
        self,
        tool_name: str,
        params: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """PreToolUse - 权限拦截"""
        return self.trigger_hook(
            HookType.PRE_TOOL_USE,
            tool_name=tool_name,
            params=params,
            **kwargs
        )
    
    def on_post_tool_use(
        self,
        tool_name: str,
        params: Dict[str, Any],
        result: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """PostToolUse - 记Trace"""
        return self.trigger_hook(
            HookType.POST_TOOL_USE,
            tool_name=tool_name,
            params=params,
            result=result,
            **kwargs
        )
    
    def on_post_write(
        self,
        path: str,
        content: str,
        safety_check_result: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """PostWrite - AST扫描"""
        return self.trigger_hook(
            HookType.POST_WRITE,
            path=path,
            content=content,
            safety_check_result=safety_check_result,
            **kwargs
        )
    
    def on_post_bash(
        self,
        command: str,
        stdout: str,
        stderr: str,
        returncode: int,
        **kwargs
    ) -> Dict[str, Any]:
        """PostBash - 解析pytest"""
        return self.trigger_hook(
            HookType.POST_BASH,
            command=command,
            stdout=stdout,
            stderr=stderr,
            returncode=returncode,
            **kwargs
        )
    
    def on_session_end(self, report: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """SessionEnd - 生成Report"""
        return self.trigger_hook(HookType.SESSION_END, report=report)
