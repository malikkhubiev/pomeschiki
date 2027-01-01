#!/usr/bin/env python3
"""Commit the Помещики site from this folder and push it to GitHub."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent
REMOTE_URL = "https://github.com/malikkhubiev/pomeschiki.git"
DEFAULT_MESSAGE = "Update the landlords site."
SITE_FILES = (
    "apple-touch-icon.png",
    "favicon-96x96.png",
    "favicon.ico",
    "favicon.svg",
    "index.html",
    "push.py",
    "site.webmanifest",
    "web-app-manifest-192x192.png",
    "web-app-manifest-512x512.png",
)


def run_git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", "-C", str(REPO_DIR), *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        details = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"git {' '.join(args)} failed:\n{details}")
    return result


def ensure_repo() -> None:
    git_dir = REPO_DIR / ".git"
    if not git_dir.exists():
        raise RuntimeError("Репозиторий должен быть в папке Помещики.")

    toplevel = Path(run_git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
    if toplevel != REPO_DIR:
        raise RuntimeError("Репозиторий должен быть в папке Помещики.")


def ensure_site_files() -> None:
    missing = [name for name in SITE_FILES if not (REPO_DIR / name).exists()]
    if missing:
        raise RuntimeError("В папке Помещики не хватает файлов: " + ", ".join(missing))


def ensure_remote() -> None:
    remotes = run_git("remote").stdout.split()
    if "origin" not in remotes:
        run_git("remote", "add", "origin", REMOTE_URL)
        return

    current = run_git("remote", "get-url", "origin").stdout.strip()
    if current.rstrip("/") != REMOTE_URL:
        run_git("remote", "set-url", "origin", REMOTE_URL)


def ensure_branch() -> str:
    branch = run_git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch == "HEAD":
        run_git("checkout", "-B", "main")
        return "main"
    return branch


def stage_site() -> None:
    run_git("add", "--", ".")


def has_staged_changes() -> bool:
    result = run_git("diff", "--cached", "--quiet", check=False)
    return result.returncode == 1


def commit_if_needed(message: str) -> None:
    if not has_staged_changes():
        print("Новых изменений для коммита нет.")
        return
    run_git("commit", "-m", message)
    print(run_git("log", "-1", "--format=%h %s").stdout.strip())


def sync_with_remote(branch: str) -> None:
    run_git("fetch", "origin")
    remote_ref = f"origin/{branch}"
    remote_exists = run_git("rev-parse", "--verify", remote_ref, check=False)
    if remote_exists.returncode != 0:
        return

    counts = run_git("rev-list", "--left-right", "--count", f"HEAD...{remote_ref}").stdout.strip()
    ahead, behind = (int(part) for part in counts.split())
    if behind:
        print(f"На GitHub есть {behind} новых коммит(ов), подтягиваю.")
        run_git("pull", "--rebase", "origin", branch)
        if ahead:
            print(f"Локально было {ahead} неотправленных коммит(ов).")


def push(branch: str) -> None:
    upstream = run_git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)
    if upstream.returncode != 0:
        run_git("push", "-u", "origin", branch)
    else:
        run_git("push", "origin", branch)
    print(f"Запушено в {REMOTE_URL} ({branch}).")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    message = " ".join(sys.argv[1:]).strip() or DEFAULT_MESSAGE

    try:
        ensure_repo()
        ensure_site_files()
        ensure_remote()
        branch = ensure_branch()
        stage_site()
        commit_if_needed(message)
        sync_with_remote(branch)
        push(branch)
    except Exception as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
