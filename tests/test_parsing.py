"""Test the tool suggestion parsing logic"""
import sys
sys.path.insert(0, '/home/zhangxulang/workspace/program/my_ai_agent/src')

from claude_code_agent.agent.loop import AgentLoop

# Test parsing with different response formats
test_cases = [
    {
        "name": "Direct JSON format",
        "response": '{\n  "tool_name": "file_read",\n  "reasoning": "I need to read the file"\n}',
        "available_tools": ["file_read", "file_write", "bash"]
    },
    {
        "name": "JSON in code block",
        "response": "```json\n{\n  \"tool_name\": \"bash\",\n  \"reasoning\": \"Run a command\"\n}\n```",
        "available_tools": ["file_read", "file_write", "bash"]
    },
    {
        "name": "Simple key-value",
        "response": '"tool_name": "glob",\n"reasoning": "Find files"',
        "available_tools": ["file_read", "file_write", "bash"]
    },
    {
        "name": "Plain text with tool name",
        "response": "I think we should use the bash tool to run the command.",
        "available_tools": ["file_read", "file_write", "bash"]
    },
    {
        "name": "Multiple tool mentions",
        "response": "Use file_read first, then bash for the command.",
        "available_tools": ["file_read", "file_write", "bash"]
    },
]

print("Testing tool suggestion parsing...\n")

# Import the _parse_tool_suggestions method directly
from claude_code_agent.agent.loop import AgentLoop

for i, test_case in enumerate(test_cases, 1):
    print(f"Test {i}: {test_case['name']}")
    print(f"Response: {test_case['response'][:100]}...")

    # Create a simple AgentLoop instance to call the method
    class SimpleLoop:
        def _parse_tool_suggestions(self, response, available_tools):
            # Copy the actual implementation here for testing
            import json
            import re

            suggestions = []
            response_lower = response.lower()
            response_stripped = response.strip()

            # Method 1: Try direct JSON
            try:
                if response_stripped.startswith('{'):
                    data = json.loads(response_stripped)
                    if isinstance(data, dict):
                        if 'tool_name' in data and 'reasoning' in data:
                            tool_name = data['tool_name']
                            if tool_name in available_tools:
                                suggestions.append({
                                    'tool_name': tool_name,
                                    'reasoning': data.get('reasoning', '')
                                })
                    elif isinstance(data, list):
                        for item in data:
                            if isinstance(item, dict) and 'tool_name' in item:
                                tool_name = item['tool_name']
                                if tool_name in available_tools:
                                    suggestions.append({
                                        'tool_name': tool_name,
                                        'reasoning': item.get('reasoning', '')
                                    })
                    if suggestions:
                        return suggestions[:3]
            except json.JSONDecodeError:
                pass

            # Method 2: Extract JSON code blocks
            json_blocks = re.findall(r'```(?:json)?\s*(\{[^}]+\})\s*```', response, re.DOTALL)
            for json_str in json_blocks:
                try:
                    data = json.loads(json_str)
                    if isinstance(data, dict) and 'tool_name' in data:
                        tool_name = data['tool_name']
                        if tool_name in available_tools:
                            return [{
                                'tool_name': tool_name,
                                'reasoning': data.get('reasoning', '')
                            }]
                except json.JSONDecodeError:
                    continue

            # Method 3: Find tool_name field
            tool_name_matches = re.findall(r'"tool_name"\s*:\s*"([^"]+)"', response, re.IGNORECASE)
            if tool_name_matches:
                for tool_name in tool_name_matches:
                    if tool_name in available_tools:
                        suggestions.append({
                            'tool_name': tool_name,
                            'reasoning': f'Extracted from response: {tool_name}'
                        })
                return suggestions[:3]

            # Method 4: Find key-value pairs with tool names
            patterns = [
                r'"(\w+)"\s*:\s*"\w+',
                r'(\w+)\s*:\s*"[a-z_]+"',
            ]

            for pattern in patterns:
                matches = re.findall(pattern, response)
                for match in matches:
                    if match in available_tools and match not in [s['tool_name'] for s in suggestions]:
                        suggestions.append({
                            'tool_name': match,
                            'reasoning': f'Found as potential tool: {match}'
                        })

            if suggestions:
                return suggestions[:3]

            # Method 5: Direct matching
            for tool in available_tools:
                if tool.lower() in response_lower:
                    escaped_tool = re.escape(tool)
                    if re.search(rf'\b{escaped_tool}\b', response, re.IGNORECASE):
                        if tool not in [s['tool_name'] for s in suggestions]:
                            suggestions.append({
                                'tool_name': tool,
                                'reasoning': f'Explicitly mentioned in response: {tool}'
                            })

            return suggestions[:3]

    loop = SimpleLoop()
    suggestions = loop._parse_tool_suggestions(
        test_case['response'],
        test_case['available_tools']
    )

    print(f"Found {len(suggestions)} suggestions:")
    for s in suggestions:
        print(f"  - {s['tool_name']}: {s['reasoning']}")
    print()

print("All tests completed!")
