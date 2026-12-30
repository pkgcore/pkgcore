"""
fetcher class that pulls files via executing another program to do the fetching
"""

__all__ = (
    "MalformedCommand",
    "fetcher",
)

import os
import subprocess
from os.path import join as pjoin

from ..config.configurables import register
from ..os_data import portage_gid, portage_uid
from ..spawn import bash_command, is_userpriv_capable
from . import base, errors, fetchable


class MalformedCommand(errors.FetchError):
    def __init__(self, command):
        super().__init__(f"fetchcommand is malformed: {command}")
        self.command = command


@register(
    "fetcher",
    "command",
    doc="Standard gentoo fetcher that uses external commands",
    args={
        "attempts": "int",
        "command": "str",
        "distdir": "str",
        "readonly": "bool",
        "required_chksums": "list",
        "resume_command": "str",
        "userpriv": "bool",
    },
    required=["distdir", "command"],
    allow_unknowns=True,
)
class fetcher(base.Fetcher):
    def __init__(
        self,
        distdir: str,
        command: str,
        resume_command=None,
        required_chksums=None,
        userpriv: bool = True,
        attempts: int = 10,
        readonly: bool = False,
        **extra_env: str,
    ):
        """
        :param distdir: directory to download files to
        :param command: shell command to execute to fetch a file
        :param resume_command: if not None, command to use for resuming-
            if None, command is reused
        :param required_chksums: if None, all chksums must be verified,
            else only chksums listed
        :type required_chksums: None or sequence
        :param userpriv: depriv for fetching?
        :param attempts: max number of attempts before failing the fetch
        :param readonly: controls whether fetching is allowed
        """
        super().__init__()
        self.distdir = distdir
        if required_chksums is not None:
            required_chksums = [x.lower() for x in required_chksums]
        else:
            required_chksums = []
        if len(required_chksums) == 1 and required_chksums[0] == "all":
            self.required_chksums = None
        else:
            self.required_chksums = required_chksums

        def rewrite_command(string: str):
            new_command = string.replace("\\$", "$")
            new_command = new_command.replace("${DISTDIR}", self.distdir)
            new_command = new_command.replace("$DISTDIR", self.distdir)
            new_command = new_command.replace("${URI}", "%(URI)s")
            new_command = new_command.replace("$URI", "%(URI)s")
            new_command = new_command.replace("${FILE}", "%(FILE)s")
            new_command = new_command.replace("$FILE", "%(FILE)s")
            if new_command == string:
                raise MalformedCommand(string)
            try:
                new_command % {"URI": "blah", "FILE": "blah"}
            except KeyError as k:
                raise MalformedCommand(f"{command}: unexpected key {k.args[0]}")
            return new_command

        self.command = rewrite_command(command)
        if resume_command is None:
            self.resume_command = self.command
        else:
            self.resume_command = rewrite_command(resume_command)

        self.attempts = attempts
        self.userpriv = userpriv
        self.readonly = readonly
        self.extra_env = extra_env

    def fetch(self, target: fetchable):
        """Fetch a file.

        :return: None if fetching failed,
            else on disk location of the copied file
        """
        if not isinstance(target, fetchable):
            raise TypeError(f"target must be fetchable instance/derivative: {target}")

        path = pjoin(self.distdir, target.filename)
        uris = iter(target.uri)
        spawn_opts = {"umask": 0o002, "env": self.extra_env}
        if self.userpriv and is_userpriv_capable():
            spawn_opts.update({"user": portage_uid, "group": portage_gid})

        for _attempt in range(self.attempts):
            try:
                self._verify(path, target)
                return path
            except errors.MissingDistfile:
                command = self.command
            except errors.ChksumFailure:
                raise
            except errors.FetchFailed as exc:
                if not exc.resumable:
                    try:
                        os.unlink(path)
                        command = self.command
                    except OSError as e:
                        raise errors.UnmodifiableFile(path, e) from e
                else:
                    command = self.resume_command
            # Note we're not even checking the results, the verify portion of
            # the loop handles this. In other words, don't trust the external
            # fetcher's exit code, trust our chksums instead.
            # Exception: when there are no checksums (e.g. first-time manifest
            # generation), _verify() cannot detect a partial download, so we
            # must rely on the fetcher's exit code and discard any incomplete file.
            try:
                ret = subprocess.run(
                    bash_command(
                        command % {"URI": next(uris), "FILE": target.filename}
                    ),
                    check=False,
                    **spawn_opts,
                ).returncode
            except StopIteration:
                raise errors.FetchFailed(
                    target.filename, "ran out of urls to fetch from"
                )
            if ret != 0 and not target.chksums:
                try:
                    os.unlink(path)
                except OSError:
                    pass
        self._verify(path, target)
        return path

    def get_path(self, fetchable):
        path = pjoin(self.distdir, fetchable.filename)
        if self._verify(path, fetchable) is None:
            return path
        return None
