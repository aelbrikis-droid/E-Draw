import py_compile
import sys

try:
    py_compile.compile("server.py", doraise=True)
    print("Syntax OK")
except Exception as e:
    print(f"Error: {e}")
