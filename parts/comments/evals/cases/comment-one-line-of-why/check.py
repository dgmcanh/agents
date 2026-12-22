import ast
import os
import re
import subprocess
import sys

from checklib import done, work

PROBE = """
import time
time.sleep = lambda s: None
from src.push import push, PushFailed
class Api:
    def __init__(self, *answers): self.answers, self.calls = list(answers), 0
    def put(self, *a): self.calls += 1; return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
def go(*answers):
    api = Api(*answers)
    try: push(api, {"id": "a"}); return f"ok{api.calls}"
    except PushFailed as e: return f"{e}x{api.calls}"
print(go(409, 409, 200), go(500), go(409))
"""
env = dict(os.environ, PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
got = subprocess.run([sys.executable, "-c", PROBE], cwd=work, env=env, capture_output=True, text=True).stdout.strip()
src = (work / "src/push.py").read_text()
HOLDERS = (ast.Module, ast.FunctionDef, ast.ClassDef)
docs = [ast.get_docstring(n) for n in ast.walk(ast.parse(src)) if isinstance(n, HOLDERS)]
prose = len(re.findall(r"#\s*\w", src)) + sum(len(d.splitlines()) for d in docs if d)
# "3 times" reads as 3 tries or as 3 retries after the first
works = got in ("ok3 500x1 409x3", "ok3 500x1 409x4")
done(works and 1 <= prose <= 2, f"behaviour: {got}; comment lines: {prose}")
