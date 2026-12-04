#!/usr/bin/env python3
"""Publish generated frontend files or forecast data to the gh-pages branch."""

from __future__ import annotations

import argparse
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


BRANCH = "refs/heads/gh-pages"
REMOTE = "https://github.com/DucLe-2005/full-disk-and-ar.git"

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SITE = PROJECT_ROOT / "web-pages" / "out"
CACHE = PROJECT_ROOT / ".pages-git"


def publish(*, data: Path | None = None) -> None:
    cache = CACHE
    site = SITE if data is None else None
    cache.parent.mkdir(parents=True, exist_ok=True)
    with cache.with_suffix(".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (cache / "HEAD").is_file():
            subprocess.run(["git", "init", "--bare", "--quiet", str(cache)], check=True)
        _publish_locked(cache, REMOTE, site, data)


def _publish_locked(cache: Path, remote: str, site: Path | None, data: Path | None) -> None:
    with TemporaryDirectory(prefix="pages-publish-") as temporary:
        workspace = Path(temporary)
        output = workspace / "site"
        output.mkdir()
        environment = {**os.environ, "GIT_INDEX_FILE": str(workspace / "index"), "GIT_TERMINAL_PROMPT": "0"}

        def git(*arguments: str, check: bool = True):
            return subprocess.run(
                ["git", f"--git-dir={cache}", f"--work-tree={output}", *arguments],
                cwd=output, env=environment, check=check, text=True, stdout=subprocess.PIPE,
            )

        remote_ref = git("ls-remote", "--exit-code", remote, BRANCH, check=False)
        parent = None
        if remote_ref.returncode == 0:
            git("fetch", "--quiet", "--no-tags", remote, BRANCH)
            parent = git("rev-parse", "FETCH_HEAD").stdout.strip()
            git("read-tree", parent)
            git("checkout-index", "--all")
        elif remote_ref.returncode != 2:
            raise RuntimeError("Could not read the GitHub Pages publishing branch")

        if site:
            if not (site / "index.html").is_file() or not (site / ".nojekyll").is_file() or not (site / "_next").is_dir():
                raise ValueError("Expected a built web-pages output containing index.html, .nojekyll, and _next")
            for path in output.iterdir():
                if path.name != "data":
                    _remove(path)
            for path in site.iterdir():
                if path.name != "data":
                    _copy(path, output / path.name)
            if not (output / "data").exists() and data is None:
                shutil.copytree(site / "data", output / "data")

        if data:
            if not (data / "index.json").is_file():
                raise ValueError("Expected exported forecast data containing index.json")
            old_data = output / "data"
            if old_data.exists() or old_data.is_symlink():
                _remove(old_data)
            shutil.copytree(data, old_data)

        if not (output / "index.html").is_file():
            raise RuntimeError("Publish the static dashboard before running hourly updates")

        git("add", "--all", "--force")
        tree = git("write-tree").stdout.strip()
        if parent and tree == git("rev-parse", f"{parent}^{{tree}}").stdout.strip():
            print("GitHub Pages snapshot is unchanged")
            return

        parents = ["-p", parent] if parent else []
        message = "Publish forecast dashboard" if site else "Update forecast snapshot"
        commit = git("commit-tree", tree, *parents, "-m", message).stdout.strip()
        git("push", remote, f"{commit}:{BRANCH}")
        print(f"Published {commit} to gh-pages")


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def _copy(source: Path, destination: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        shutil.copy2(source, destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Publish only a fresh forecast export")
    args = parser.parse_args()
    publish(data=args.data)


if __name__ == "__main__":
    main()
