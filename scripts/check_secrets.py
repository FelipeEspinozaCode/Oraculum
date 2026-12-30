"""Escáner de secretos y archivos sensibles en el árbol actual y en Git."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
MAX_HISTORY_BLOB_BYTES = 2 * 1024 * 1024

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


def _repo_root() -> Path:
    override = os.getenv("ORACULUM_SECRET_SCAN_ROOT")
    return Path(override).resolve() if override else DEFAULT_REPO_ROOT


def _tracked_files(repo_root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=repo_root,
        capture_output=True,
        check=True,
    )
    return [
        item
        for item in result.stdout.decode("utf-8", errors="replace").split("\0")
        if item
    ]


def _is_forbidden_path(rel_path: str) -> bool:
    return any(pattern.search(rel_path) for pattern in FORBIDDEN_PATH_PATTERNS)


def scan_files(
    files: list[str], repo_root: Path = DEFAULT_REPO_ROOT
) -> list[tuple[str, str]]:
    findings: list[tuple[str, str]] = []
    for rel_path in files:
        if _is_forbidden_path(rel_path):
            findings.append((rel_path, "archivo sensible rastreado"))

        path = repo_root / rel_path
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


def _rev_list_objects(repo_root: Path) -> list[tuple[str, str]]:
    result = subprocess.run(
        ["git", "rev-list", "--objects", "--all"],
        cwd=repo_root,
        capture_output=True,
        check=True,
    )
    objects: list[tuple[str, str]] = []
    for line in result.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2 and parts[0] and parts[1]:
            objects.append((parts[0], parts[1]))
    return objects


def _object_metadata(
    repo_root: Path, shas: list[str]
) -> dict[str, tuple[str, int]]:
    if not shas:
        return {}
    result = subprocess.run(
        ["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
        input=("\n".join(shas) + "\n").encode("utf-8"),
        cwd=repo_root,
        capture_output=True,
        check=True,
    )
    metadata: dict[str, tuple[str, int]] = {}
    for line in result.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) == 3:
            metadata[parts[0]] = (parts[1], int(parts[2]))
    return metadata


def _fetch_blobs(repo_root: Path, shas: list[str]) -> dict[str, bytes]:
    if not shas:
        return {}
    result = subprocess.run(
        ["git", "cat-file", "--batch"],
        input=("\n".join(shas) + "\n").encode("utf-8"),
        cwd=repo_root,
        capture_output=True,
        check=True,
    )
    out = result.stdout
    contents: dict[str, bytes] = {}
    offset = 0
    for requested in shas:
        newline = out.find(b"\n", offset)
        if newline < 0:
            break
        header = out[offset:newline].decode("utf-8", errors="replace").split()
        offset = newline + 1
        if len(header) < 3 or header[1] == "missing":
            continue
        sha, obj_type, size_text = header[0], header[1], header[2]
        size = int(size_text)
        content = out[offset : offset + size]
        offset += size
        if offset < len(out) and out[offset : offset + 1] == b"\n":
            offset += 1
        if obj_type == "blob":
            contents[requested or sha] = content
    return contents


def _history_findings(repo_root: Path) -> list[tuple[str, str]]:
    objects = _rev_list_objects(repo_root)
    unique_shas = list(dict.fromkeys(sha for sha, _ in objects))
    metadata = _object_metadata(repo_root, unique_shas)
    blob_shas = [
        sha
        for sha in unique_shas
        if metadata.get(sha, ("", 0))[0] == "blob"
        and metadata.get(sha, ("", 0))[1] <= MAX_HISTORY_BLOB_BYTES
    ]
    contents = _fetch_blobs(repo_root, blob_shas)

    findings: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for sha, rel_path in objects:
        obj_type, _ = metadata.get(sha, ("", 0))
        if obj_type != "blob":
            continue
        if _is_forbidden_path(rel_path):
            key = f"history-path:{sha}:{rel_path}"
            value = (key, "archivo sensible en historial Git")
            if value not in seen:
                seen.add(value)
                findings.append(value)

        raw = contents.get(sha)
        if raw is None or b"\0" in raw[:4096]:
            continue
        text = raw.decode("utf-8", errors="replace")
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                key = f"history-secret:{sha}:{rel_path}"
                value = (key, f"{label} en historial Git")
                if value not in seen:
                    seen.add(value)
                    findings.append(value)
    return findings


def _load_baseline(repo_root: Path) -> set[str]:
    baseline_path = repo_root / "scripts" / "secret-scan-baseline.json"
    if not baseline_path.is_file():
        return set()
    try:
        data = json.loads(baseline_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(
            f"[SECRET-SCAN] Baseline inválido ({baseline_path}): {exc}",
            file=sys.stderr,
        )
        return set()
    entries = data.get("entries", []) if isinstance(data, dict) else []
    return {
        entry["key"]
        for entry in entries
        if isinstance(entry, dict) and isinstance(entry.get("key"), str)
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--history",
        dest="scan_history",
        action="store_true",
        default=True,
        help="Escanea blobs/rutas retenidas en el historial Git (por defecto).",
    )
    parser.add_argument(
        "--no-history",
        dest="scan_history",
        action="store_false",
        help="Limita el escaneo a los archivos rastreados actuales.",
    )
    args = parser.parse_args(argv)
    repo_root = _repo_root()

    try:
        files = _tracked_files(repo_root)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(
            f"[SECRET-SCAN] No se pudo listar archivos rastreados: {exc}",
            file=sys.stderr,
        )
        return 2

    findings = scan_files(files, repo_root=repo_root)
    baselined_count = 0
    if args.scan_history:
        try:
            history_findings = _history_findings(repo_root)
        except (OSError, subprocess.CalledProcessError) as exc:
            print(
                f"[SECRET-SCAN] No se pudo inspeccionar el historial: {exc}",
                file=sys.stderr,
            )
            return 2
        baseline = _load_baseline(repo_root)
        for finding in history_findings:
            if finding[0] in baseline:
                baselined_count += 1
            else:
                findings.append(finding)

    if findings:
        for path, label in findings:
            print(f"[SECRET-SCAN] {path}: {label}")
        return 1

    suffix = (
        f"; {baselined_count} hallazgo(s) histórico(s) en baseline"
        if args.scan_history
        else ""
    )
    print(f"[SECRET-SCAN] OK ({len(files)} archivos rastreados{suffix})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
