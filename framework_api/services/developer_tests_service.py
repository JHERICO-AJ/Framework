"""DeveloperTestsService -- runs the developer's OWN tests (backend `dotnet test`, frontend `vitest`) on the commit of a PR.

The code is downloaded with the GitHub CLI the tester is signed in with (`gh api repos/<repo>/tarball/<ref>`, a read-only GET), unpacked into its own new folder under
DEV_TESTS_DIR and run there. Nothing of the repository is changed and the developers' working copy is never touched. The tests run with a MINIMAL environment (no variable
of this project's .env, so no token or password of the QA framework reaches the repository's code). Every run writes its full output to DEV_TESTS_DIR/logs as evidence.
Opt-in (DEV_TESTS=1): it executes the repository's code on this machine.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tarfile

from shared.config.settings import BACKEND_REF, BACKEND_REPO, DEV_TESTS_DIR, DEV_TESTS_TIMEOUT_S

KEPT_VARIABLES = ("PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA",
                  "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA", "DOTNET_ROOT", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")


class DeveloperTestsService:
    def __init__(self, repo=BACKEND_REPO, ref=BACKEND_REF, work_dir=DEV_TESTS_DIR, timeout_s=DEV_TESTS_TIMEOUT_S):
        self.repo = repo
        self.ref = ref
        self.work_dir = self._with_uppercase_drive(work_dir)
        self.timeout_s = timeout_s
        self.source_dir = os.path.join(self.work_dir, self.ref, "source")
        self.log_dir = os.path.join(self.work_dir, self.ref, "logs")
        self.sdk_dir = os.path.abspath(os.path.join(self.work_dir, "..", "dotnet_sdk"))     # optional private .NET SDK (reports/dotnet_sdk), see dotnet-install

    @staticmethod
    def _with_uppercase_drive(path):
        """Absolute path with an upper-case drive letter (vitest compares paths as text: a lower-case drive makes it fail with 'failed to find the runner')."""
        absolute = os.path.abspath(path)
        return absolute[0].upper() + absolute[1:] if len(absolute) > 1 and absolute[1] == ":" else absolute

    def _clean_environment(self):
        environment = {name: value for name, value in os.environ.items() if name.upper() in KEPT_VARIABLES}
        if os.path.isfile(os.path.join(self.sdk_dir, "dotnet.exe")):
            environment["DOTNET_ROOT"] = self.sdk_dir
            environment["PATH"] = self.sdk_dir + os.pathsep + environment.get("PATH", "")
        environment.update({"CI": "1", "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "DOTNET_CLI_UI_LANGUAGE": "en", "VSLANG": "1033", "NO_COLOR": "1"})
        return environment

    def download_source(self):
        """Unpacks the commit into its own empty folder (reused when it is already there). Returns the path of the repository root.
        The single top folder of the archive is dropped: with it some paths of the repository go over the 260 characters Windows allows."""
        if not os.path.isdir(self.source_dir) or not os.listdir(self.source_dir):
            os.makedirs(self.source_dir, exist_ok=True)
            archive = os.path.join(self.work_dir, self.ref, "source.tar.gz")
            with open(archive, "wb") as target:
                done = subprocess.run(["gh", "api", f"repos/{self.repo}/tarball/{self.ref}"], stdout=target, stderr=subprocess.PIPE, timeout=self.timeout_s)
            if done.returncode != 0:
                raise RuntimeError(f"the source could not be downloaded: {done.stderr.decode('utf-8', 'replace').strip()[:160]}")
            try:
                with tarfile.open(archive) as bundle:
                    members = []
                    for member in bundle.getmembers():
                        _, _, inner = member.name.partition("/")
                        if inner:
                            member.name = inner
                            members.append(member)
                    bundle.extractall(self.source_dir, members=members, filter="data")
            except Exception:
                shutil.rmtree(self.source_dir, ignore_errors=True)          # never leave a half-unpacked source to be reused
                raise
        return self.source_dir

    def dotnet_sdk_major_versions(self):
        environment = self._clean_environment()
        executable = shutil.which("dotnet", path=environment["PATH"])
        if not executable:
            return []
        listing = subprocess.run([executable, "--list-sdks"], capture_output=True, text=True, timeout=60, env=environment).stdout
        return sorted({int(match) for match in re.findall(r"^(\d+)\.", listing, re.MULTILINE)})

    def target_framework_major(self, repository_root):
        """The .NET major version the test projects target (from tests/Directory.Build.props), or None."""
        props = os.path.join(repository_root, "back_omniOps", "tests", "Directory.Build.props")
        if not os.path.isfile(props):
            return None
        found = re.search(r"<TargetFramework>net(\d+)\.", open(props, encoding="utf-8-sig").read())
        return int(found.group(1)) if found else None

    def run(self, command, cwd, log_name):
        """Runs `command` in `cwd` with the minimal environment; saves the whole output as DEV_TESTS_DIR/<ref>/logs/<log_name>.txt. Returns (exit_code, output)."""
        os.makedirs(self.log_dir, exist_ok=True)
        environment = self._clean_environment()
        executable = shutil.which(command[0], path=environment["PATH"]) or command[0]
        done = subprocess.run([executable] + command[1:], cwd=cwd, env=environment, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=self.timeout_s)
        output = done.stdout + ("\n--- stderr ---\n" + done.stderr if done.stderr.strip() else "")
        with open(os.path.join(self.log_dir, f"{log_name}.txt"), "w", encoding="utf-8") as handle:
            handle.write(f"$ {' '.join(command)}\n(exit code {done.returncode})\n\n{output}")
        return done.returncode, output

    def run_backend_tests(self, repository_root, name_filter="RateLimitingTests", filter_expression=None, log_name="backend_rate_limiting_tests"):
        """`dotnet test` of the Integration.Tests project. `name_filter` is a class/method name part; `filter_expression` replaces it with a complete dotnet --filter expression."""
        project = os.path.join("back_omniOps", "tests", "Integration.Tests", "Integration.Tests.csproj")
        expression = filter_expression or f"FullyQualifiedName~{name_filter}"
        return self.run(["dotnet", "test", project, "--filter", expression, "--logger", "console;verbosity=detailed"], repository_root, log_name)

    def run_frontend_tests(self, repository_root, test_file):
        """Installs the dependencies (once; no install scripts of the dependencies are executed) and runs the project's own `npm test` on one test file."""
        front = os.path.join(repository_root, "front_omniOps")
        if not os.path.isdir(os.path.join(front, "node_modules")):
            code, output = self.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], front, "frontend_npm_ci")
            if code != 0:
                return code, output
        return self.run(["npm", "test", "--", test_file, "--reporter=verbose"], front, "frontend_http_client_tests")
