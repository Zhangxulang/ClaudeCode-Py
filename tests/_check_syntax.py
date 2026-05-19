"""语法检查"""
import ast, sys

files = [
    r"D:\my_ai_agent\my_ai_agent\src\claude_code_agent\config\settings.py",
    r"D:\my_ai_agent\my_ai_agent\src\claude_code_agent\__init__.py",
    r"D:\my_ai_agent\my_ai_agent\src\claude_code_agent\cli\main.py",
]
for f in files:
    try:
        with open(f, encoding="utf-8") as fh:
            ast.parse(fh.read())
        print(f"[OK] {f.split(chr(92))[-1]}")
    except SyntaxError as e:
        print(f"[FAIL] {f.split(chr(92))[-1]}: {e}")
        sys.exit(1)
print("All files syntax OK")
