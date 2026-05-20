import sys, os
sys.path.insert(0, r"D:\my_ai_agent\my_ai_agent\src")

# 导入 providers 包，这会触发所有 ProviderFactory.register() 调用
from claude_code_agent.providers.base import ProviderFactory

print("Registered providers:", ProviderFactory.list_providers())
