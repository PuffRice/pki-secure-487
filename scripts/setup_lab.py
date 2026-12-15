#!/usr/bin/env python3
"""Prepare a synthetic, isolated lab environment."""

from pathlib import Path
import os
import shutil
import socket
import sys


ROOT = Path(__file__).resolve().parents[1]
HOSTS_ENTRIES = (
    ("127.0.0.1", "portal.dhrubotara.test"),
    ("127.0.0.1", "api.dhrubotara.test"),
    ("127.0.0.1", "branch-01.dhrubotara.test"),
)


def require_tool(name: str) -> None:
    if shutil.which(name) is None:
        raise SystemExit(f"Required tool not found: {name}")


def verify_hostnames() -> None:
    for _, name in HOSTS_ENTRIES:
        # Synthetic names must not resolve outside this lab host.
        ip = socket.gethostbyname_ex(name)[2]
        if ip and not all(address.startswith(("127.", "10.", "192.168.", "172.")) for address in ip):
            raise SystemExit(f"{name} unexpectedly resolves outside a private lab address: {ip}")


def main() -> int:
    require_tool("openssl")
    for directory in (
        "portal", "tls", "monitoring", "post-quantum",
        "deployment/services", "docs/S", "evidence/S", "tests/S",
    ):
        (ROOT / directory).mkdir(parents=True, exist_ok=True)

    print("Lab directories prepared:")
    for directory in ("portal", "tls", "monitoring", "post-quantum",
                      "deployment/services", "docs/S", "evidence/S", "tests/S"):
        print(f"  {ROOT / directory}")

    print("\nRequired lab host entries:")
    for ip, name in HOSTS_ENTRIES:
        print(f"  {ip} {name}")
    print("\nNetwork isolation: use a host-only/internal Docker or VM network.")
    print("Do not bridge .test test traffic to university, home or public Wi-Fi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
