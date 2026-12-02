import os
import tempfile

# Honor Hermes scratch directory rather than Python's Windows TEMP precedence.
if os.environ.get("TMPDIR"):
    tempfile.tempdir = os.environ["TMPDIR"]
