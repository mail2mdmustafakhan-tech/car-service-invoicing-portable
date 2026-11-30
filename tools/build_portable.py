"""Build and smoke-test the Windows x64 release from this source checkout."""

from __future__ import annotations

import hashlib
import os
import shutil
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from http.client import HTTPConnection, HTTPException
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
DIST = ROOT / "dist"
RUNTIME_ASSET = "python-3.12.16-win-x64.tar.gz"
RUNTIME_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/20261124/"
    "cpython-3.12.16%2B20261124-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
)
RUNTIME_SHA256 = "96694b50dcfde13d56e40346ddaa552a9cd650290e9b933cecf83c1d82226960"
ARCHIVE = "ARC-Invoicing-Windows-x64.zip"
LAUNCHER_FILES = (
    "Start Invoicing.cmd",
    "Start Here.txt",
    "runtime/launch.py",
    "runtime/lan-ip.ps1",
    "runtime/Start on Office Network.cmd",
)


def download_runtime() -> Path:
    archive = BUILD / RUNTIME_ASSET
    if not archive.exists():
        partial = archive.with_suffix(".download")
        subprocess.run(
            ["curl.exe", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
             "--max-time", "180", "--output", str(partial), RUNTIME_URL],
            check=True,
        )
        if hashlib.sha256(partial.read_bytes()).hexdigest() != RUNTIME_SHA256:
            raise RuntimeError("Downloaded Python archive has an unexpected SHA-256 checksum.")
        partial.replace(archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != RUNTIME_SHA256:
        raise RuntimeError(f"{archive} is damaged. Remove the cached archive and build again.")
    return archive


def copy_locked_packages(destination: Path) -> None:
    for pin in (ROOT / "requirements-portable.txt").read_text(encoding="ascii").splitlines():
        name, version = pin.split("==", 1)
        package = metadata.distribution(name)
        if package.version != version or package.files is None:
            raise RuntimeError(f"Expected installed distribution {pin}; rebuild the development environment.")
        for entry in package.files:
            rel = Path(str(entry))
            if rel.is_absolute() or ".." in rel.parts or "__pycache__" in rel.parts:
                continue
            if rel.suffix.lower() in {".pyc", ".pth"}:
                continue
            source = package.locate_file(entry)
            target = destination / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)


def assemble(folder: Path, extracted: Path) -> None:
    runtime = folder / "runtime"
    shutil.copytree(
        extracted, runtime, ignore=shutil.ignore_patterns(
            "site-packages", "Scripts", "test", "tests", "__pycache__", "*.pyc", "*.pdb",
            "include", "libs", "tcl", "tkinter", "idlelib",
        ),
    )
    if not (runtime / "python.exe").is_file() or not (runtime / "Lib").is_dir():
        raise RuntimeError("The archive does not contain the expected Windows Python layout.")
    (runtime / "python312._pth").write_text(".\nLib\nDLLs\npackages\n..\n", encoding="ascii")
    copy_locked_packages(runtime / "packages")
    shutil.copytree(
        ROOT / "app", folder / "app",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.db*", "*.sqlite*", ".env*"),
    )
    for relative in LAUNCHER_FILES:
        to = folder / relative
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "portable" / relative, to)
    shutil.copy2(ROOT / "LICENSE", runtime / "ARC Invoicing LICENSE.txt")


def smoke_test(folder: Path) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = os.environ.copy()
    env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32")
    env["CARSERVICE_NO_AUTOBACKUP"] = "1"
    env["PYTHONPATH"] = str(folder / "unavailable-system-python")
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(
            [str(folder / "runtime" / "python.exe"), "-B", str(folder / "runtime" / "launch.py"),
             "--no-browser", "--port", str(port)],
            cwd=folder, env=env, stdout=log, stderr=log,
        )
        try:
            deadline = time.monotonic() + 20
            while process.poll() is None and time.monotonic() < deadline:
                connection = HTTPConnection("127.0.0.1", port, timeout=2)
                try:
                    connection.request("GET", "/")
                    response = connection.getresponse()
                    if response.status == 200 and b"Dashboard" in response.read():
                        print("Portable runtime opened the dashboard on a fresh database.")
                        return
                except (OSError, HTTPException):
                    pass
                finally:
                    connection.close()
                time.sleep(0.2)
            log.seek(0)
            raise RuntimeError(log.read().decode(errors="replace") or "Portable startup check failed.")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)


def main() -> None:
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8:
        raise SystemExit("Use 64-bit Python 3.12 on Windows to build this package.")
    for output in (BUILD, DIST):
        output.mkdir(exist_ok=True)
        if output.resolve() != output:
            raise RuntimeError(f"Use a direct directory for {output.name}.")
    source = download_runtime()
    with tempfile.TemporaryDirectory(dir=BUILD, prefix="arc-release-") as work:
        temporary = Path(work)
        unpacked = temporary / "unpacked"
        unpacked.mkdir()
        with tarfile.open(source) as archive:
            archive.extractall(unpacked, filter="data")
        folder = temporary / "car-service-invoicing-portable"
        assemble(folder, unpacked / "python")
        smoke_test(folder)
        output = temporary / ARCHIVE
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as package:
            for directory in ("app", "runtime"):
                for path in sorted((folder / directory).rglob("*")):
                    if path.is_file():
                        package.write(path, path.relative_to(temporary))
            for relative in ("Start Invoicing.cmd", "Start Here.txt"):
                path = folder / relative
                package.write(path, path.relative_to(temporary))
        with zipfile.ZipFile(output) as package:
            if package.testzip() is not None:
                raise RuntimeError("The release ZIP did not pass validation.")
        output.replace(DIST / ARCHIVE)
    print(f"Windows portable release: {DIST / ARCHIVE}")


if __name__ == "__main__":
    main()
