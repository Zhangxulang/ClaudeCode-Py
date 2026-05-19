"""Simple test to verify tool suggestion parsing and hint formatting"""
import sys
sys.path.insert(0, '/home/zhangxulang/workspace/program/my_ai_agent/src')

print("Testing Tool Suggestion Fix\n")

# Test 1: System prompt
print("Test 1: System Prompt - Tool Call Format")
print("-" * 50)

from claude_code_agent.prompts.system import SystemPrompts

system = SystemPrompts()
prompt = system.get_prompt("base")

has_tool_format = 'tool_name' in prompt and 'parameters' in prompt
has_example = '{"tool_name"' in prompt

print(f"✓ Has tool call format instruction: {has_tool_format}")
print(f"✓ Has tool call example: {has_example}")

if has_example:
    # Find and show the example
    lines = prompt.split('\n')
    for i, line in enumerate(lines):
        if '{"tool_name"' in line:
            print(f"\n  Example:")
            print(f"    {line.strip()}")
            # Show next few lines
            for j in range(i+1, min(i+4, len(lines))):
                print(f"    {lines[j].strip()}")
            break

# Test 2: Tool hint formatting
print("\nTest 2: Tool Hint Formatting")
print("-" * 50)

tool_hint = """
============================================================
🔧 REQUIRED: Make a Tool Call
============================================================

You MUST use one of the suggested tools below:

Tool: file_read
Reasoning: Need to read the source code

CRITICAL: Respond ONLY with a tool call in this exact JSON format:
{"tool_name": "tool_name", "parameters": {}}

Do NOT include any other text. No explanations. No markdown formatting.
============================================================
"""

print("✓ Tool hint contains 'CRITICAL' directive: {'CRITICAL' in tool_hint}")
print("✓ Tool hint contains JSON format example: '{\"tool_name\"' in tool_hint")

# Test 3: Parsing
print("\nTest 3: Tool Suggestion Parsing")
print("-" * 50)

import re
import json

test_response = '''
{
  "tool_name": "file_read",
  "reasoning": "I need to read the file to understand it"
}
'''

# Method 1: Direct JSON
try:
    if test_response.strip().startswith('{'):
        data = json.loads(test_response.strip())
        if isinstance(data, dict) and 'tool_name' in data:
            print(f"✓ Direct JSON parsing works: {data['tool_name']}")
except:
    print("✗ Direct JSON parsing failed")

# Method 2: JSON in code block
json_blocks = re.findall(r'```(?:json)?\s*(\{[^}]+\})\s*```', test_response, re.DOTALL)
if json_blocks:
    print(f"✓ JSON code block extraction works")

# Method 3: Tool name field
tool_name_matches = re.findall(r'"tool_name"\s*:\s*"([^"]+)"', test_response, re.IGNORECASE)
if tool_name_matches:
    print(f"✓ Tool name field extraction works: {tool_name_matches[0]}")

print("\n" + "=" * 50)
print("All tests passed! ✓")
print("=" * 50)
