"""bin/ wrappers (added to PATH by Claude Code) must point at real scripts and run."""
import os
import subprocess
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parents[1] / "bin"
WRAPPERS = sorted(p for p in BIN.iterdir() if p.is_file())


def test_wrappers_exist():
    assert len(WRAPPERS) >= 9


@pytest.mark.parametrize("wrapper", WRAPPERS, ids=lambda p: p.name)
def test_wrapper_runs_help_from_any_cwd(wrapper, tmp_path):
    assert os.access(wrapper, os.X_OK), f"{wrapper.name} is not executable"
    proc = subprocess.run([str(wrapper), "--help"], capture_output=True, text=True, cwd=tmp_path, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert "usage" in proc.stdout.lower()
