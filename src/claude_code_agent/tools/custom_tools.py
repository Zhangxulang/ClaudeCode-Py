"""自定义工具系统"""
from typing import Any, Dict, List, Optional, Callable
from loguru import logger

from .base import BaseTool, ToolExecutionContext, ToolResult


class CustomToolManager:
    """自定义工具管理器"""

    def __init__(self):
        self.tools: Dict[str, type[BaseTool]] = {}
        self.tool_instances: Dict[str, BaseTool] = {}

    def register_tool(
        self,
        tool_class: type[BaseTool],
        name: Optional[str] = None
    ) -> None:
        """注册自定义工具类"""
        tool_name = name or tool_class.__name__.lower()
        if tool_name in self.tools:
            logger.warning(f"⚠️  Tool already registered: {tool_name}")
            return

        self.tools[tool_name] = tool_class
        logger.info(f"✅ Registered custom tool: {tool_name} ({tool_class.__name__})")

    def create_tool_instance(
        self,
        tool_name: str,
        **kwargs
    ) -> Optional[BaseTool]:
        """创建工具实例"""
        tool_class = self.tools.get(tool_name)
        if not tool_class:
            logger.error(f"❌ Tool not found: {tool_name}")
            return None

        try:
            instance = tool_class(**kwargs)
            self.tool_instances[tool_name] = instance
            return instance
        except Exception as e:
            logger.error(f"❌ Failed to create tool instance: {e}")
            return None

    def get_tools(self) -> List[BaseTool]:
        """获取所有已创建的工具实例"""
        return list(self.tool_instances.values())

    def list_tools(self) -> List[Dict[str, Any]]:
        """列出所有已注册的工具"""
        return [
            {
                "name": name,
                "class": tool_class.__name__,
                "description": tool_class.description
            }
            for name, tool_class in self.tools.items()
        ]


# 全局工具管理器实例
_tool_manager: Optional[CustomToolManager] = None


def get_custom_tool_manager() -> CustomToolManager:
    """获取全局工具管理器"""
    global _tool_manager
    if _tool_manager is None:
        _tool_manager = CustomToolManager()
    return _tool_manager


class UserDefinedTool(BaseTool):
    """用户自定义工具基类"""

    def __init__(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        permission_context: Optional[Any] = None
    ):
        self._name = name
        self._description = description
        self._input_schema = input_schema
        super().__init__(permission_context or self._create_default_context())

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def input_json_schema(self) -> Optional[dict]:
        return self._input_schema

    async def execute(
        self,
        input_data: Dict[str, Any],
        context: ToolExecutionContext
    ) -> ToolResult:
        """执行自定义工具"""
        try:
            # 子类应该实现这个方法
            raise NotImplementedError(
                "UserDefinedTool.execute() must be implemented by subclass"
            )
        except NotImplementedError:
            pass

    def _create_default_context(self) -> Any:
        """创建默认上下文"""
        from ..models.permission import create_permission_context
        return create_permission_context(cwd=os.getcwd())


class FunctionToToolConverter:
    """函数到工具的转换器"""

    @staticmethod
    def convert_function(
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        input_schema: Optional[Dict[str, Any]] = None
    ) -> UserDefinedTool:
        """将 Python 函数转换为工具"""

        # 获取函数签名
        import inspect
        sig = inspect.signature(func)

        # 如果没有提供名称，使用函数名
        tool_name = name or func.__name__

        # 如果没有提供描述，使用函数文档字符串
        tool_description = description or func.__doc__ or f"Tool: {tool_name}"

        # 生成输入 schema
        if input_schema:
            tool_input_schema = input_schema
        else:
            tool_input_schema = FunctionToToolConverter._generate_schema_from_func(func, sig)

        # 创建工具类
        class FunctionTool(UserDefinedTool):
            def __init__(self):
                super().__init__(tool_name, tool_description, tool_input_schema)

            async def execute(
                self,
                input_data: Dict[str, Any],
                context: ToolExecutionContext
            ) -> ToolResult:
                try:
                    result = func(**input_data)
                    return ToolResult.success(result)
                except Exception as e:
                    logger.error(f"❌ Function execution error: {e}")
                    return ToolResult.failure(f"❌ Tool execution failed: {e}")

        return FunctionTool()

    @staticmethod
    def _generate_schema_from_func(
        func: Callable,
        sig: inspect.Signature
    ) -> Dict[str, Any]:
        """从函数生成输入 schema"""
        properties = {}
        required = []

        for param_name, param in sig.parameters.items():
            if param_name == "self":
                continue

            param_type = str(param.annotation)
            if param.annotation == inspect.Parameter.empty:
                param_type = "string"

            properties[param_name] = {
                "type": param_type,
                "description": param.description or f"Parameter: {param_name}"
            }

            if not param.default == inspect.Parameter.empty:
                required.append(param_name)

        return {
            "type": "object",
            "properties": properties,
            "required": required if required else None
        }


class ToolDecorator:
    """工具装饰器"""

    def __init__(
        self,
        name: Optional[str] = None,
        description: Optional[str] = None,
        input_schema: Optional[Dict[str, Any]] = None
    ):
        self.name = name
        self.description = description
        self.input_schema = input_schema

    def __call__(self, func: Callable) -> UserDefinedTool:
        """将函数转换为工具"""
        converter = FunctionToToolConverter()
        return converter.convert_function(
            func,
            name=self.name,
            description=self.description,
            input_schema=self.input_schema
        )


# 装饰器实例
tool = ToolDecorator
