"""Launch only on loopback. Use --data-dir for isolated QA instances."""

import argparse
from pathlib import Path

import uvicorn

from phi_local.app import create_app


def main():
    parser = argparse.ArgumentParser(description="Phi Local · Phigros local dashboard")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", type=Path, default=None)
    arguments = parser.parse_args()
    app = create_app(arguments.data_dir)
    print(f"Phi Local: http://127.0.0.1:{arguments.port}  (Ctrl+C to stop)")
    uvicorn.run(app, host="127.0.0.1", port=arguments.port, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()
