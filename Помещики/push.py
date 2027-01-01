#!/usr/bin/env python3
"""Commit the Помещики site and push it to GitHub."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parent
SITE_FOLDER = SITE_DIR.name
REMOTE_URL = "https://github.com/malikkhubiev/pomeschiki.git"
DEFAULT_MESSAGE = "Update the landlords site."
ROOT_SITE_FILES = (
    "apple-touch-icon.png",
    "favicon-96x96.png",
    "favicon.ico",
    "favicon.svg",
    "site.webmanifest",
    "web-app-manifest-192x192.png",
    "web-app-manifest-512x512.png",
)
SITE_FILES = ROOT_SITE_FILES + ("index.html",)


def run_git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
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


def find_repo_root(start: Path) -> Path:
    current = start
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
    raise RuntimeError("Не найден git-репозиторий рядом с папкой Помещики.")


def ensure_site_files() -> None:
    missing = [name for name in SITE_FILES if not (SITE_DIR / name).exists()]
    if missing:
        raise RuntimeError("В папке Помещики не хватает файлов: " + ", ".join(missing))


def ensure_remote(repo: Path) -> None:
    remotes = run_git(repo, "remote").stdout.split()
    if "origin" not in remotes:
        run_git(repo, "remote", "add", "origin", REMOTE_URL)
        return

    current = run_git(repo, "remote", "get-url", "origin").stdout.strip()
    if current.rstrip("/") != REMOTE_URL:
        run_git(repo, "remote", "set-url", "origin", REMOTE_URL)


def ensure_branch(repo: Path) -> str:
    branch = run_git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch == "HEAD":
        run_git(repo, "checkout", "-B", "main")
        return "main"
    return branch


def remove_root_site_copies(repo: Path) -> None:
    if repo.resolve() == SITE_DIR:
        return

    for name in ROOT_SITE_FILES:
        leftover = repo / name
        nested = SITE_DIR / name
        if leftover.exists() and nested.exists():
            leftover.unlink()

    root_index = repo / "index.html"
    nested_index = SITE_DIR / "index.html"
    if root_index.exists() and nested_index.exists():
        text = root_index.read_text(encoding="utf-8", errors="replace")
        if "Красноармейская" in text or "apartment-tenure" in text:
            root_index.write_text(redirect_html(), encoding="utf-8")


def redirect_html() -> str:
    target = f"./{SITE_FOLDER}/"
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta http-equiv="refresh" content="0; url={target}">
    <link rel="canonical" href="{target}">
    <title>Помещики</title>
    <script>location.replace({target!r});</script>
</head>
<body>
    <p><a href="{target}">Помещики</a></p>
</body>
</html>
"""


def stage_site(repo: Path) -> None:
    if repo.resolve() == SITE_DIR:
        run_git(repo, "add", "--", ".")
        return

    run_git(repo, "add", "--", SITE_FOLDER)
    if (repo / "index.html").exists():
        run_git(repo, "add", "--", "index.html")
    if (repo / ".gitignore").exists():
        run_git(repo, "add", "--", ".gitignore")

    tracked_root = run_git(repo, "ls-files", "--", *ROOT_SITE_FILES).stdout.splitlines()
    for name in tracked_root:
        run_git(repo, "rm", "--cached", "--ignore-unmatch", "--", name)


def has_staged_changes(repo: Path) -> bool:
    result = run_git(repo, "diff", "--cached", "--quiet", check=False)
    return result.returncode == 1


def commit_if_needed(repo: Path, message: str) -> None:
    if not has_staged_changes(repo):
        print("Новых изменений для коммита нет.")
        return
    run_git(repo, "commit", "-m", message)
    print(run_git(repo, "log", "-1", "--format=%h %s").stdout.strip())


def sync_with_remote(repo: Path, branch: str) -> None:
    run_git(repo, "fetch", "origin")
    remote_ref = f"origin/{branch}"
    remote_exists = run_git(repo, "rev-parse", "--verify", remote_ref, check=False)
    if remote_exists.returncode != 0:
        return

    counts = run_git(repo, "rev-list", "--left-right", "--count", f"HEAD...{remote_ref}").stdout.strip()
    ahead, behind = (int(part) for part in counts.split())
    if behind:
        print(f"На GitHub есть {behind} новых коммит(ов), подтягиваю.")
        run_git(repo, "pull", "--rebase", "origin", branch)
        if ahead:
            print(f"Локально было {ahead} неотправленных коммит(ов).")


def push(repo: Path, branch: str) -> None:
    upstream = run_git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)
    if upstream.returncode != 0:
        run_git(repo, "push", "-u", "origin", branch)
    else:
        run_git(repo, "push", "origin", branch)
    print(f"Запушено в {REMOTE_URL} ({branch}).")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    message = " ".join(sys.argv[1:]).strip() or DEFAULT_MESSAGE

    try:
        ensure_site_files()
        repo = find_repo_root(SITE_DIR)
        ensure_remote(repo)
        branch = ensure_branch(repo)
        remove_root_site_copies(repo)
        stage_site(repo)
        commit_if_needed(repo, message)
        sync_with_remote(repo, branch)
        push(repo, branch)
    except Exception as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
