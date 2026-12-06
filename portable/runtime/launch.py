from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import threading
import webbrowser
from contextlib import ExitStack
from ipaddress import IPv4Address
from pathlib import Path

import uvicorn


ROOT = Path(__file__).resolve().parents[1]
LOCAL_HOST = "127.0.0.1"
DEFAULT_PORT = 8001


def office_ip() -> str:
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run(
        [str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(ROOT / "runtime" / "lan-ip.ps1")],
        capture_output=True, text=True, timeout=15, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    address = IPv4Address(result.stdout.strip())
    if address.is_loopback or address.is_link_local or address.is_unspecified:
        raise ValueError("The staff network address is unavailable.")
    return str(address)


def show_address(server: uvicorn.Server, finished: threading.Event, url: str, open_browser: bool) -> None:
    while not server.started:
        if finished.wait(0.1):
            return
    print(f"\nOpen ARC Invoicing at {url}", flush=True)
    if open_browser:
        try:
            opened = webbrowser.open(url)
        except OSError:
            opened = False
        if not opened:
            print("Open the address above in your browser.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the portable ARC Invoicing app.")
    parser.add_argument("--office-network", action="store_true", help="also listen on the office network")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    addresses = [LOCAL_HOST]
    if args.office_network:
        try:
            addresses.append(office_ip())
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Could not find the office network address: {error}", file=sys.stderr)
            print("Connect to staff Wi-Fi or Ethernet and try again.", file=sys.stderr)
            return 1

    os.environ["CARSERVICE_PORTABLE"] = "1"
    os.environ["CARSERVICE_DB"] = str(ROOT / "data" / "carservice.db")
    with ExitStack() as stack:
        listeners = []
        for address in addresses:
            listener = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                listener.bind((address, args.port))
            except OSError as error:
                print(f"Could not open {address}:{args.port}: {error}", file=sys.stderr)
                print("Close an existing portable app window using this port and try again.", file=sys.stderr)
                return 1
            listeners.append(listener)

        print("Starting ARC Invoicing Portable. Keep this window open.", flush=True)
        print("Press Ctrl+C in this window to stop.", flush=True)
        if args.office_network:
            print(f"Staff network link: http://{addresses[1]}:{args.port}/", flush=True)
        server = uvicorn.Server(
            uvicorn.Config("app.main:app", host=LOCAL_HOST, port=args.port, use_colors=False)
        )
        finished = threading.Event()
        threading.Thread(
            target=show_address,
            args=(server, finished, f"http://{LOCAL_HOST}:{args.port}/", not args.no_browser),
            daemon=True,
        ).start()
        try:
            server.run(sockets=listeners)
        finally:
            finished.set()
        return 0 if server.started else 1


if __name__ == "__main__":
    raise SystemExit(main())
