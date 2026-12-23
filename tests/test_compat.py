"""Code phải chạy được trên Python 3.11 (nhiều hosting / Debian dùng 3.11): dịch thử mọi file .py bằng python3.11 nếu có."""
from __future__ import annotations

import shutil
import subprocess

import pytest

from .conftest import ROOT

PY311 = shutil.which("python3.11")


@pytest.mark.skipif(PY311 is None, reason="máy không có python3.11")
def test_all_sources_compile_on_python311():
    code = ("import pathlib,sys\nbad=[]\n"
            "for p in pathlib.Path(sys.argv[1]).rglob('*.py'):\n"
            "    if any(x in p.parts for x in ('.venv','.pydeps','node_modules')): continue\n"
            "    try: compile(p.read_text(encoding='utf-8'), str(p), 'exec')\n"
            "    except SyntaxError as e: bad.append(f'{p}:{e.lineno}: {e.msg}')\n"
            "print('\\n'.join(bad)); sys.exit(1 if bad else 0)\n")
    r = subprocess.run([PY311, "-c", code, str(ROOT)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout
