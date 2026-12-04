"""GitHubSourceService -- reads files of the application repository at one commit. STRICTLY READ-ONLY.

It uses the GitHub CLI (`gh`) the tester is already signed in with (no token is read, stored or typed anywhere) and makes ONE kind of call: `gh api` (a GET) to
repos/<repo>/contents/<path>?ref=<ref> and repos/<repo>/git/trees/<ref>. Nothing is cloned, nothing is written, the working copy of the developers is never touched.
Without `gh`, without BACKEND_REPO/BACKEND_REF or without access, the source checks skip instead of failing.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess

from shared.config.settings import BACKEND_REF, BACKEND_REPO, HTTP_TIMEOUT_S

GH_TIMEOUT_S = max(HTTP_TIMEOUT_S, 30)


class GitHubSourceService:
    def __init__(self, repo=BACKEND_REPO, ref=BACKEND_REF):
        self.repo = repo
        self.ref = ref
        self._files = {}
        self._tree = None

    def unavailable_reason(self):
        """Why the source cannot be read (a sentence for the skip message), or None when it can."""
        if not self.repo or not self.ref:
            return "set BACKEND_REPO and BACKEND_REF in .env"
        if not shutil.which("gh"):
            return "the GitHub CLI (gh) is not installed"
        try:
            self.list_files()
        except RuntimeError as problem:
            return str(problem)
        return None

    def _get(self, endpoint, accept=None):
        command = ["gh", "api", endpoint] + (["-H", f"Accept: {accept}"] if accept else [])
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=GH_TIMEOUT_S)
        if done.returncode != 0:
            raise RuntimeError(f"gh api could not read {endpoint.split('?')[0]}: {done.stderr.strip()[:160]}")
        return done.stdout

    def list_files(self):
        """Paths of every file of the repository at the reviewed commit."""
        if self._tree is None:
            tree = json.loads(self._get(f"repos/{self.repo}/git/trees/{self.ref}?recursive=1"))
            self._tree = [entry["path"] for entry in tree["tree"] if entry["type"] == "blob"]
        return self._tree

    def find_files(self, folder, name_pattern):
        """Paths under `folder` whose path matches the regular expression `name_pattern`."""
        return [path for path in self.list_files() if path.startswith(folder) and re.search(name_pattern, path)]

    def read(self, path):
        """Text of the file at the reviewed commit (BOM removed)."""
        if path not in self._files:
            self._files[path] = self._get(f"repos/{self.repo}/contents/{path}?ref={self.ref}", accept="application/vnd.github.raw").lstrip("﻿")
        return self._files[path]
