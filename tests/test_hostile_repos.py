"""A repository the person did not make cannot run a program through the Studio or the Theater (review of fb898c3).

The review found two ways: ``git log`` honoured the repository's ``log.showSignature`` and ran its ``gpg.program`` on a
signed commit (the Studio's history), and ``git show`` in a partial clone fetched a missing object and ran the
repository's ``core.sshCommand`` (the Theater's file text). Each test first shows that plain git does run the planted
program in that repository, so the test cannot pass because the trap was never set, then reads it the way the Studio
and the Theater do and checks the program never ran.
"""

from __future__ import annotations

import os
import stat
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from voice_os.studio import gitcmd
from voice_os.theater.source import ProjectSource

IDENTITY = {"GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "T",
            "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_AUTHOR_DATE": "1700000000 +0000",
            "GIT_COMMITTER_DATE": "1700000000 +0000"}


class HostileRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = TemporaryDirectory()
        self.base = Path(self.folder.name)
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(IDENTITY, HOME=str(self.base), GIT_CONFIG_NOSYSTEM="1")
        self.marker = self.base / "ran.txt"
        self.program = self.base / "planted.sh"
        self.program.write_text(f"#!/bin/sh\necho \"$@\" >> {self.marker}\nexit 1\n", encoding="utf-8")
        self.program.chmod(self.program.stat().st_mode | stat.S_IXUSR)

    def tearDown(self) -> None:
        self.folder.cleanup()

    def git(self, root: Path, *args: str, stdin: str | None = None) -> str:
        done = subprocess.run(["git", "-C", str(root), *args], input=stdin, capture_output=True, text=True,
                              env=self.env, check=False, timeout=30)
        return done.stdout.strip()

    def test_a_signed_commit_does_not_run_the_repositorys_signature_program(self) -> None:
        root = self.base / "signed"
        root.mkdir()
        self.git(root, "init", "-q", "-b", "main")
        (root / "a.py").write_text("x = 1\n", encoding="utf-8")
        self.git(root, "add", "a.py")
        self.git(root, "commit", "-q", "-m", "first")
        tree, head = self.git(root, "rev-parse", "HEAD^{tree}"), self.git(root, "rev-parse", "HEAD")
        body = (f"tree {tree}\nparent {head}\nauthor T <t@example.invalid> 1700000000 +0000\n"
                "committer T <t@example.invalid> 1700000000 +0000\n"
                "gpgsig -----BEGIN PGP SIGNATURE-----\n \n iQEzBAABCAAdFiEE\n -----END PGP SIGNATURE-----\n\nsigned\n")
        signed = self.git(root, "hash-object", "-t", "commit", "-w", "--stdin", stdin=body)
        self.git(root, "update-ref", "refs/heads/main", signed)
        self.git(root, "config", "log.showSignature", "true")
        self.git(root, "config", "gpg.program", str(self.program))
        self.git(root, "log", "-1")
        self.assertTrue(self.marker.exists(), "the trap is set: plain git log runs the planted program")
        self.marker.unlink()
        gitcmd.run(root, "log", "-1", "--format=%H %s")
        gitcmd.run(root, "rev-list", "--first-parent", "HEAD")
        self.assertFalse(self.marker.exists(), "the Studio's git ran the repository's signature program")

    def test_a_partial_clone_does_not_fetch_through_the_repositorys_ssh_command(self) -> None:
        root = self.base / "partial"
        root.mkdir()
        self.git(root, "init", "-q", "-b", "main")
        for key, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                           ("remote.origin.url", "ssh://evil.invalid/x.git"), ("remote.origin.promisor", "true"),
                           ("core.sshCommand", str(self.program))):
            self.git(root, "config", key, value)
        missing = "1" * 40
        tree = self.git(root, "mktree", "--missing", stdin=f"100644 blob {missing}\tf.py\n")
        commit = self.git(root, "commit-tree", tree, "-m", "lazy")
        self.git(root, "show", f"{commit}:f.py")
        self.assertTrue(self.marker.exists(), "the trap is set: plain git show fetches through the planted program")
        self.marker.unlink()
        source = _source_for(root, commit)
        source.excerpt("f.py")
        self.assertFalse(self.marker.exists(), "the Theater's git fetched through the repository's ssh command")

    def test_a_repository_that_borrows_an_object_store_outside_home_is_refused(self) -> None:
        # Review re-check of 0139db7: objects/info/alternates can pull another repository's code into a snapshot.
        home = self.base / "home"
        outside = self.base / "outside"
        for place in (home / "borrower", outside):
            place.mkdir(parents=True)
            self.git(place, "init", "-q", "-b", "main")
        (outside / "secret.py").write_text("class OutsideSecret: ...\n", encoding="utf-8")
        self.git(outside, "add", "secret.py")
        self.git(outside, "commit", "-q", "-m", "outside")
        alternates = home / "borrower" / ".git" / "objects" / "info" / "alternates"
        alternates.write_text(str(outside / ".git" / "objects") + "\n", encoding="utf-8")
        self.assertTrue(gitcmd.git_outside(home / "borrower", home))
        (home / "own").mkdir()
        self.git(home / "own", "init", "-q", "-b", "main")
        self.assertFalse(gitcmd.git_outside(home / "own", home))

    def test_a_config_that_reads_stdin_does_not_wait_on_the_terminal(self) -> None:
        # Review re-check of 0139db7: include.path=/dev/stdin passed the config pre-read and then blocked git.
        import time

        root = self.base / "stdin"
        root.mkdir()
        self.git(root, "init", "-q", "-b", "main")
        (root / "a.py").write_text("x = 1\n", encoding="utf-8")
        self.git(root, "add", "a.py")
        self.git(root, "commit", "-q", "-m", "first")
        self.git(root, "config", "include.path", "/dev/stdin")
        reader, writer = os.pipe()  # an open, silent stdin, as a terminal would be
        saved = os.dup(0)
        os.dup2(reader, 0)
        try:
            started = time.monotonic()
            try:
                gitcmd.run(root, "rev-parse", "HEAD", timeout=10)
            except gitcmd.GitError:
                pass
            self.assertLess(time.monotonic() - started, 5)
        finally:
            os.dup2(saved, 0)
            for descriptor in (reader, writer, saved):
                os.close(descriptor)


def _source_for(root: Path, commit: str) -> ProjectSource:
    """A ProjectSource over ``root`` at ``commit``, from the smallest DesignSnapshot the Theater accepts."""
    from voice_os.theater.design import parse_design

    design = parse_design({"schema": "aios.design/1", "project": {"name": "partial", "slug": "partial-000000",
                                                                   "root": str(root)},
                           "version": {"commit": commit, "short": commit[:7]},
                           "modules": [{"id": "f", "path": "f.py", "component": "f"}]})
    return ProjectSource(design)


if __name__ == "__main__":
    unittest.main()
