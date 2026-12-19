#!/usr/bin/env python3
"""project_check.py — verify a patch by building and testing it in an ISOLATED COPY.

bug-tracer's README lists what goes wrong with a harness that edits a live checkout: failures
masked by pipes, no isolated branch, rollback that discards work, `git add -A`. This check
avoids all of those by construction:
  * the user's tree is copied to a temp dir (build dirs, .git and node_modules excluded) and never written to;
  * the baseline test results are taken on an unmodified copy first, so a test that already fails
    (bug-tracer's `ntt` does, as shipped) is not blamed on the patch;
  * every command's exit code is checked, nothing is piped through `tail`;
  * the patch is accepted only if it builds and no previously-passing test now fails.
It never commits or stages anything.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

EXCLUDE = {".git", "build", "build-asan", "node_modules", ".rattle-work", "__pycache__"}
LINE = re.compile(r"Test\s+#\d+:\s+(\S+)\s+\.+\s*(?:\*+)?(Passed|Failed|Not Run|Timeout|Exception|SEGFAULT|Subprocess)", re.I)


@dataclass
class Result:
    ok: bool
    built: bool
    passed: set
    failed: set
    log: str


class ProjectCheck:
    def __init__(self, root: Path, configure=None, build=None, test=None, timeout: int = 1200) -> None:
        self.root = Path(root).resolve()
        self.configure = configure or ["cmake", "-S", ".", "-B", "build", "-DCMAKE_BUILD_TYPE=Release"]
        self.build = build or ["cmake", "--build", "build", "--parallel", "2"]
        self.test = test or ["ctest", "--test-dir", "build", "--output-on-failure"]
        self.timeout = timeout
        self._baseline: Result | None = None

    def _copy(self, dst: Path) -> None:
        shutil.copytree(self.root, dst, ignore=lambda d, names: [n for n in names if n in EXCLUDE])

    def _run(self, cwd: Path, cmd: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=self.timeout)

    def run(self, rel: str | None = None, new_src: str | None = None) -> Result:
        with tempfile.TemporaryDirectory(prefix="projcheck-") as td:
            work = Path(td) / "tree"
            self._copy(work)
            if rel is not None:
                (work / rel).write_text(new_src or "")
            for step in (self.configure, self.build):
                r = self._run(work, step)
                if r.returncode != 0:
                    return Result(False, False, set(), set(), f"$ {' '.join(step)}\n{(r.stdout + r.stderr)[-3000:]}")
            r = self._run(work, self.test)          # nonzero is normal when a test fails; we parse names
            out = r.stdout + r.stderr
            passed, failed = set(), set()
            for name, status in LINE.findall(out):
                (passed if status.lower() == "passed" else failed).add(name)
            if not passed and not failed:
                return Result(False, True, set(), set(), "no test results parsed:\n" + out[-2000:])
            return Result(True, True, passed, failed, out[-2000:])

    def baseline(self) -> Result:
        if self._baseline is None:
            self._baseline = self.run()
        return self._baseline

    def verify(self, rel: str, new_src: str) -> tuple[bool, str]:
        base = self.baseline()
        if not base.built:
            return False, "baseline does not build, so no patch can be judged:\n" + base.log
        res = self.run(rel, new_src)
        if not res.built:
            return False, "patched tree does not build:\n" + res.log
        regress = sorted(base.passed - res.passed)
        if regress:
            return False, f"patch breaks tests that passed before: {regress}"
        fixed = sorted(base.failed & res.passed)
        note = f"{len(res.passed)} pass, {len(res.failed)} fail (baseline: {len(base.passed)} pass, {len(base.failed)} fail)"
        if fixed:
            note += f"; newly passing: {fixed}"
        return True, note
