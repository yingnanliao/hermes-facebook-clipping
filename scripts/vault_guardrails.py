# -*- coding: utf-8 -*-
"""Obsidian Vault deterministic guardrail checker.

Checks target markdown files (or git-changed files) for:
1. Files larger than 10 MB (Git/GitHub block rule).
2. Cloud-drive conflict files (*conflict*.md / *衝突*).
3. LCDI Frontmatter (`type`, `note_Type`) and >= 2 [[Wiki Links]] on knowledge notes.
"""

from __future__ import annotations

import argparse
import io
import re
import subprocess
import sys
from pathlib import Path

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
WIKI_LINK_RE = re.compile(r"\[\[[^\]]+\]\]")
CONFLICT_RE = re.compile(r"(conflict|\(衝突\)|（衝突）)", re.IGNORECASE)

EXEMPT_PREFIXES = (
    ".agents/",
    ".git/",
    ".obsidian/",
    ".gemini/",
    "90_Templates/",
    "99_Agent_Space/",
    "00_Inbox/",
    "node_modules/",
)
EXEMPT_FILES = {"AGENTS.md", "CLAUDE.md", "README.md", "index.md", "log.md", "待整理.md"}
CHECKED_NOTE_ROOTS = ("Clippings/", "知識庫/", "創作庫/")


def run_git_status(vault_root: Path) -> list[tuple[str, Path]]:
    """Return list of (status_code, relative_path) from git status --porcelain."""
    proc = subprocess.run(
        ["git", "-c", "core.quotepath=false", "status", "--porcelain"],
        cwd=vault_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        return []
    items: list[tuple[str, Path]] = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        status = line[:2]
        raw_path = line[3:].strip()
        if " -> " in raw_path:
            raw_path = raw_path.split(" -> ", 1)[1].strip()
        raw_path = raw_path.strip('"')
        items.append((status, Path(raw_path)))
    return items


def check_frontmatter_and_links(file_path: Path) -> list[str]:
    """Verify LCDI frontmatter (`type`, `note_Type`) and >= 2 Wiki Links."""
    issues: list[str] = []
    try:
        text = file_path.read_text(encoding="utf-8")
    except Exception as exc:
        return [f"無法讀取檔案 ({exc})"]

    if not text.startswith("---"):
        issues.append("缺少 YAML Frontmatter (---)")
    else:
        end_idx = text.find("\n---", 3)
        if end_idx == -1:
            issues.append("YAML Frontmatter 未正確閉合")
        else:
            fm = text[3:end_idx]
            if not re.search(r"^type\s*:", fm, re.MULTILINE):
                issues.append("Frontmatter 缺少第一層 `type`")
            if not re.search(r"^note_Type\s*:", fm, re.MULTILINE):
                issues.append("Frontmatter 缺少第二層 `note_Type`")

    links = WIKI_LINK_RE.findall(text)
    if len(links) < 2:
        issues.append(f"雙向 [[Wiki Links]] 不足 2 個（目前 {len(links)} 個）")
    return issues


def is_checked_note(rel_posix: str, name: str) -> bool:
    """Return True if note falls under LCDI-enforced knowledge folders."""
    if name in EXEMPT_FILES or rel_posix.startswith(EXEMPT_PREFIXES):
        return False
    return rel_posix.startswith(CHECKED_NOTE_ROOTS)


def scan_vault(vault_root: Path, scan_all: bool, explicit_files: list[str] | None = None) -> int:
    """Run deterministic checks and return exit code (0=pass, 1=violations)."""
    errors: list[str] = []
    warnings: list[str] = []

    if explicit_files:
        candidates = []
        for f in explicit_files:
            p = Path(f)
            if not p.is_absolute():
                p = (vault_root / p).resolve()
            if p.is_file():
                try:
                    candidates.append(p.relative_to(vault_root))
                except ValueError:
                    candidates.append(p)
    elif scan_all:
        candidates = [
            p.relative_to(vault_root)
            for p in vault_root.rglob("*")
            if p.is_file() and not p.relative_to(vault_root).as_posix().startswith((".git/", ".obsidian/", "node_modules/"))
        ]
    else:
        status_items = run_git_status(vault_root)
        candidates = [rel for st, rel in status_items if "D" not in st and (vault_root / rel).is_file()]

    checked_notes = 0
    for rel in candidates:
        full_path = rel if rel.is_absolute() else (vault_root / rel)
        rel_posix = rel.as_posix()

        size = full_path.stat().st_size
        if size > MAX_FILE_BYTES:
            errors.append(f"[>10MB 大檔禁止提交] {rel_posix} ({size / (1024 * 1024):.2f} MB)")

        if CONFLICT_RE.search(full_path.name):
            errors.append(f"[衝突檔禁令] {rel_posix} — 請先核對合併後再處理")

        if full_path.suffix.lower() == ".md" and (explicit_files or is_checked_note(rel_posix, full_path.name)):
            if full_path.name not in EXEMPT_FILES:
                checked_notes += 1
                for issue in check_frontmatter_and_links(full_path):
                    warnings.append(f"[LCDI/連結規範] {rel_posix}: {issue}")

    mode_label = "指定檔案檢查" if explicit_files else ("全庫掃描" if scan_all else "Git 變更掃描")
    print(f"=== Obsidian Vault 護欄檢查 ({mode_label}) ===")
    print(f"掃描檔案數: {len(candidates)}｜核檢筆記數: {checked_notes}")

    if errors:
        print("\n[RED - 阻斷項目]")
        for item in errors:
            print(f"  - {item}")

    if warnings:
        print("\n[YELLOW - 規範提醒]")
        for item in warnings:
            print(f"  - {item}")

    if not errors and not warnings:
        print("\n[GREEN] 所有檢查全數通過！")

    return 1 if errors or warnings else 0


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Obsidian Vault deterministic guardrail checker")
    parser.add_argument("--vault", default=".", help="Path to Obsidian Vault root")
    parser.add_argument("--all", action="store_true", help="Scan entire vault instead of git-changed files only")
    parser.add_argument("--files", nargs="*", help="Explicit file paths to verify (works without Git)")
    args = parser.parse_args()

    vault_root = Path(args.vault).resolve()
    return scan_vault(vault_root, scan_all=args.all, explicit_files=args.files)


if __name__ == "__main__":
    raise SystemExit(main())
