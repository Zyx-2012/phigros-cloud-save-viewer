"""Build a Windows x64 release from explicit public inputs, never the user's state."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE_SHA256 = "e921fe5307e29bf6fd00000dd594356affd3a7b044e52720c7f10decbdc305b9"
EXCLUDED = {
    ".git",
    ".local",
    ".hermes",
    ".codex",
    ".agents",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    "AGENT.md",
    "AGENTS.md",
    "HERMES.md",
    "PLAN.md",
    "VERIFICATION.md",
}


def ignore(directory, names):
    return {
        name
        for name in names
        if name in EXCLUDED
        or name.endswith((".pyc", ".pyo", ".pth"))
        or name in {"site-packages", "direct_url.json", "sitecustomize.py", "usercustomize.py"}
    }


def copy(src, dst):
    if src.is_dir():
        shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True, symlinks=False)
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def main():
    if sys.platform != "win32" or sys.version_info[:3] != (3, 14, 7):
        raise SystemExit("Build requires Windows x64 and Python 3.14.7")
    node = Path(shutil.which("node") or "")
    if not node.is_file() or hashlib.sha256(node.read_bytes()).hexdigest() != NODE_SHA256:
        raise SystemExit("Node executable does not match the published 26.7.0 win-x64 checksum")
    with (ROOT / "pyproject.toml").open("rb") as project:
        version = tomllib.load(project)["project"]["version"]
    with tempfile.TemporaryDirectory(prefix="phi-release-build-") as work:
        work = Path(work)
        stage = work / "Phi-Local"
        stage.mkdir()
        env = os.environ.copy()
        env["UV_PROJECT_ENVIRONMENT"] = str(work / "venv")
        env["UV_LINK_MODE"] = "copy"
        subprocess.run(
            ["uv", "sync", "--locked", "--no-dev", "--python", sys.executable], cwd=ROOT, env=env, check=True
        )
        for name in (
            "README.md",
            "LICENSE",
            "THIRD_PARTY.md",
            "pyproject.toml",
            "uv.lock",
            "package.json",
            "run.py",
            "start.bat",
            "phi_local",
            "web",
            "scripts/launch.py",
            "scripts/render_report.cjs",
            "third_party",
            "data/songs.tsv",
            "data/difficulty.tsv",
            "data/chart_videos.json",
            "data/chart_video_pages.json",
            "vendor/Phi-CloudAction-python/PhiCloudAction",
            "vendor/Phi-CloudAction-python/LICENSE",
            "vendor/Phi-CloudAction-python/README.md",
            "vendor/Phi-CloudAction-python/pyproject.toml",
            "vendor/PhigrosLibrary/LICENSE",
            "vendor/PhigrosLibrary/python/LICENSE",
            "vendor/PhigrosLibrary/python/README.md",
            "vendor/PhigrosLibrary/python/pyproject.toml",
            "vendor/PhigrosLibrary/python/src",
            "vendor/phi-plugin/LICENSE",
            "vendor/phi-plugin/model/game/b30Analysis.js",
            "vendor/phi-plugin/resources/LICENSE",
            "vendor/phi-plugin/resources/html",
        ):
            copy(ROOT / name, stage / name)
        bat = stage / "start.bat"
        bat.write_bytes(bat.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
        runtime = stage / "runtime/python"
        base = Path(sys.base_prefix)
        for name in (
            "python.exe",
            "python3.dll",
            "python314.dll",
            "vcruntime140.dll",
            "vcruntime140_1.dll",
            "LICENSE.txt",
            "DLLs",
            "Lib",
        ):
            copy(base / name, runtime / name)
        site = runtime / "Lib/site-packages"
        copy(work / "venv/Lib/site-packages", site)
        copy(node, stage / "runtime/node/node.exe")
        copy(node.parent / "LICENSE", stage / "runtime/node/LICENSE")
        output = ROOT / f"dist/phigros-cloud-save-viewer-v{version}-windows-x64.zip"
        output.parent.mkdir(exist_ok=True)
        temporary = output.with_suffix(".zip.tmp")
        with zipfile.ZipFile(
            temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True
        ) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    relative = path.relative_to(stage.parent)
                    if EXCLUDED.intersection(relative.parts) or path.is_symlink():
                        raise RuntimeError(f"Unsafe entry: {relative}")
                    archive.write(path, relative.as_posix())
        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("ZIP integrity check failed")
            print("Archive entries:", len(archive.infolist()))
        temporary.replace(output)
        digest = hashlib.file_digest(output.open("rb"), "sha256").hexdigest()
        print("Archive:", output)
        print("Bytes:", output.stat().st_size)
        print("SHA256:", digest)


if __name__ == "__main__":
    main()
