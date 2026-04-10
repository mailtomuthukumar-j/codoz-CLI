"""
Tool Registry — Central registry for callable tools.

Decouples agents from tools by providing a registry that maps tool
names to callable functions. Tools can be swapped without changing
agent code.
"""

import importlib
import inspect
from pathlib import Path
from typing import Callable, Optional, Any


class ToolRegistry:
    """
    Central registry for tools that agents can call.
    
    Auto-registers all tools from the tools/ directory on load.
    Tools are referenced by name, not by direct import.
    """

    def __init__(self):
        """Initialize an empty tool registry."""
        self._tools: dict[str, dict] = {}
        self._auto_registered = False

    def register(
        self,
        name: str,
        fn: Callable,
        description: str = "",
        agent_type: str = "all"
    ) -> None:
        """
        Register a tool function.
        
        Args:
            name: Unique tool name
            fn: Callable function
            description: Human-readable description
            agent_type: Which agent type can use this tool
        """
        sig = inspect.signature(fn)
        
        self._tools[name] = {
            'name': name,
            'function': fn,
            'description': description,
            'agent_type': agent_type,
            'parameters': list(sig.parameters.keys())
        }

    def call(self, name: str, **kwargs) -> Any:
        """
        Call a registered tool by name.
        
        Args:
            name: Tool name to call
            **kwargs: Arguments to pass to the tool
            
        Returns:
            Result from the tool function
            
        Raises:
            KeyError: If tool is not registered
        """
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered")
        
        tool = self._tools[name]
        return tool['function'](**kwargs)

    def list_tools(self, agent_type: Optional[str] = None) -> list[dict]:
        """
        List all registered tools.
        
        Args:
            agent_type: Optional filter by agent type
            
        Returns:
            List of tool metadata dictionaries
        """
        tools = []
        for tool in self._tools.values():
            if agent_type is None or tool['agent_type'] == agent_type or tool['agent_type'] == 'all':
                tools.append({
                    'name': tool['name'],
                    'description': tool['description'],
                    'agent_type': tool['agent_type'],
                    'parameters': tool['parameters']
                })
        return tools

    def get_tool(self, name: str) -> Callable:
        """
        Get a tool function by name.
        
        Args:
            name: Tool name
            
        Returns:
            The tool function
            
        Raises:
            KeyError: If tool is not registered
        """
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered")
        return self._tools[name]['function']

    def is_registered(self, name: str) -> bool:
        """Check if a tool is registered."""
        return name in self._tools

    def unregister(self, name: str) -> bool:
        """
        Unregister a tool.
        
        Args:
            name: Tool name to remove
            
        Returns:
            True if tool was removed, False if not found
        """
        if name in self._tools:
            del self._tools[name]
            return True
        return False

    def _auto_register_tools(self) -> None:
        """Automatically register all tools from the tools/ directory."""
        if self._auto_registered:
            return
        
        tools_dir = Path(__file__).parent.parent / "tools"
        
        if not tools_dir.exists():
            self._auto_registered = True
            return
        
        for tool_file in tools_dir.glob("*.py"):
            if tool_file.stem in ("__init__", "__pycache__"):
                continue
            
            try:
                module_name = f"tools.{tool_file.stem}"
                module = importlib.import_module(module_name)
                
                for name in dir(module):
                    obj = getattr(module, name)
                    if callable(obj) and not name.startswith('_'):
                        self.register(
                            name=name,
                            fn=obj,
                            description=obj.__doc__ or f"Tool: {name}",
                            agent_type="all"
                        )
            except Exception as e:
                print(f"[ToolRegistry] Failed to auto-register from {tool_file}: {e}")
        
        self._auto_registered = True


_global_registry: Optional[ToolRegistry] = None


def get_tool_registry() -> ToolRegistry:
    """Get the global tool registry instance (singleton)."""
    global _global_registry
    if _global_registry is None:
        _global_registry = ToolRegistry()
        _global_registry._auto_register_tools()
    return _global_registry


def register_tool(
    name: str,
    fn: Callable,
    description: str = "",
    agent_type: str = "all"
) -> None:
    """
    Convenience function to register a tool in the global registry.
    
    Args:
        name: Unique tool name
        fn: Callable function
        description: Human-readable description
        agent_type: Which agent type can use this tool
    """
    get_tool_registry().register(name, fn, description, agent_type)
