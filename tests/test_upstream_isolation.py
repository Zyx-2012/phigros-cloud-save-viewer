def test_parser_does_not_install_global_loggers_or_exception_hook(tmp_path):
    import subprocess
    import sys

    source = """
import logging, sys
before_handlers = list(logging.getLogger().handlers)
before_hook = sys.excepthook
import PhiCloudAction
assert logging.getLogger().handlers == before_handlers
assert sys.excepthook is before_hook
from pathlib import Path
assert not Path('log').exists()
"""
    result = subprocess.run(
        [sys.executable, "-c", source], check=False, cwd=tmp_path, text=True, capture_output=True
    )
    assert result.returncode == 0, result.stderr
