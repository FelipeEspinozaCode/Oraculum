"""Escáner básico de secretos y archivos sensibles rastreados por Git."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PATH_PATTERNS = (
    re.compile(r"(^|/)\.env$"),
    re.compile(r"(^|/)\.env\.(?!example$)"),
    re.compile(r"^data/"),
    re.compile(r"\.(?:db|sqlite3|log|pem|key)(?:-.*)?$"),
)

SECRET_PATTERNS = {
    "DeepSeek API key": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
}


def _tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
    )
    return [
        item
        for item in result.stdout.decode("utf-8", errors="replace").split("\0")
        if item
    ]


def scan_files(files: list[str]) -> list[tuple[str, str]]:
    findings: list[tuple[str, str]] = []
    for rel_path in files:
        if any(pattern.search(rel_path) for pattern in FORBIDDEN_PATH_PATTERNS):
            findings.append((rel_path, "archivo sensible rastreado"))

        path = REPO_ROOT / rel_path
        if not path.is_file():
            continue
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if b"\0" in raw[:4096]:
            continue
        text = raw.decode("utf-8", errors="replace")
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                findings.append((rel_path, label))
    return findings


def main() -> int:
    try:
        files = _tracked_files()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"[SECRET-SCAN] No se pudo listar archivos rastreados: {exc}", file=sys.stderr)
        return 2

    findings = scan_files(files)
    if findings:
        for path, label in findings:
            print(f"[SECRET-SCAN] {path}: {label}")
        return 1

    print(f"[SECRET-SCAN] OK ({len(files)} archivos rastreados)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
