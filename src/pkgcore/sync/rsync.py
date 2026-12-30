__all__ = (
    "Syncer",
    "rsync_timestamp_syncer",
)

import copy
import os
import socket
import tempfile
import time
import typing
from datetime import UTC
from email.utils import parsedate_to_datetime
from itertools import islice
from os.path import join as pjoin

from ..config.configurables import register
from . import base


@register(
    "syncer",
    "rsync",
    args={
        "basedir": "str",
        "compress": "bool",
        "conn_timeout": "str",
        "excludes": "list",
        "extra_opts": "list",
        "includes": "list",
        "opts": "list",
        "proxy": "str",
        "retries": "str",
        "uri": "str",
        "usersync": "bool",
    },
    required=["basedir", "uri"],
)
class Syncer(base.ExternalSyncer):
    __slots__ = (
        "excludes",
        "hostname",
        "includes",
        "is_ipv6",
        "retries",
        "rsh",
        "use_proxy",
    )

    default_excludes: typing.ClassVar[tuple[str, ...]] = (
        "/distfiles",
        "/local",
        "/packages",
    )
    default_includes: typing.ClassVar[tuple[str, ...]] = ()
    default_conn_timeout: typing.ClassVar[int] = 15
    default_opts: typing.ClassVar[tuple[str, ...]] = (
        "--recursive",
        "--delete",
        "--delete-delay",
        "--perms",
        "--times",
        "--compress",
        "--force",
        "--links",
        "--safe-links",
        "--stats",
        "--human-readable",
        "--timeout=180",
        "--whole-file",  # this one probably shouldn't be a default
    )

    default_retries: typing.ClassVar[int] = 5
    binary: typing.ClassVar[str] = "rsync"

    @classmethod
    def _parse_uri(cls, raw_uri):
        if not raw_uri.startswith("rsync://") and not raw_uri.startswith("rsync+"):
            raise base.UriError(raw_uri, "doesn't start with rsync:// nor rsync+")

        if raw_uri.startswith("rsync://"):
            return None, raw_uri

        proto = raw_uri.split(":", 1)
        proto[0] = proto[0].split("+", 1)[1]
        cls.require_binary(proto[0])
        return proto[0], f"rsync:{proto[1]}"

    def __init__(
        self,
        basedir: str,
        uri: str,
        conn_timeout=default_conn_timeout,
        usersync=False,
        compress=False,
        excludes=(),
        includes=(),
        retries=default_retries,
        proxy=None,
        opts: typing.Sequence[str] = (),
        extra_opts=(),
    ):
        uri = uri.rstrip(os.path.sep) + os.path.sep
        self.rsh, uri = self._parse_uri(uri)
        super().__init__(basedir, uri, default_verbosity=1, usersync=usersync)
        self.hostname = self.parse_hostname(self.uri)
        if self.rsh:
            self.rsh = self.require_binary(self.rsh)
        self.opts = list(opts) if opts else list(self.default_opts)
        self.opts.extend(extra_opts)
        if compress:
            self.opts.append("--compress")
        self.opts.append(f"--contimeout={int(conn_timeout)}")
        self.excludes = list(self.default_excludes) + list(excludes)
        self.includes = list(self.default_includes) + list(includes)
        self.retries = int(retries)
        self.use_proxy = proxy is not None
        if self.use_proxy:
            self.env["RSYNC_PROXY"] = proxy  # pyright: ignore[reportArgumentType]
        self.is_ipv6 = "--ipv6" in self.opts or "-6" in self.opts
        self.is_ipv6 = self.is_ipv6 and socket.has_ipv6

    @staticmethod
    def parse_hostname(uri):
        return uri[len("rsync://") :].split("@", 1)[-1].split("/", 1)[0]

    def _get_ips(self) -> typing.Iterator[str]:
        if self.use_proxy:
            # If we're using a proxy, name resolution is best left to the proxy.
            yield self.hostname
            return

        af_fam = socket.AF_INET
        if self.is_ipv6:
            af_fam = socket.AF_INET6
        try:
            for ipaddr in socket.getaddrinfo(
                self.hostname, None, af_fam, socket.SOCK_STREAM
            ):
                yield str(ipaddr[4][0])
        except OSError as e:
            raise base.SyncError(
                f"DNS resolution failed for {self.hostname!r}: {e.strerror}"
            )

    def _sync(self, verbosity, force=False) -> bool:
        opts = list(self.opts)
        if self.rsh:
            opts.append("-e")
            opts.append(self.rsh)
        opts.extend(f"--exclude={x}" for x in self.excludes)
        opts.extend(f"--include={x}" for x in self.includes)
        if verbosity < 0:
            opts.append("--quiet")
        elif verbosity > 0:
            opts.extend("-v" for x in range(verbosity))

        # zip limits to the shortest iterable
        ret = None
        for ip in islice(self._get_ips(), self.retries):
            cmd = [
                self.binary_path,
                self.uri.replace(self.hostname, ip, 1),
                self.basedir,
            ] + opts

            ret = self._spawn(cmd)
            if ret == 0:
                return True
            elif ret == 1:
                raise base.SyncError(f"rsync command syntax error: {' '.join(cmd)}")
            elif ret == 11:
                raise base.SyncError("rsync ran out of disk space")
        # need to do something here instead of just restarting...
        # else:
        #     print(ret)
        raise base.SyncError("all attempts failed")


@register(
    "syncer",
    "rsync_timestamp",
    doc="rsync only when the serverside 'metadata/timestamp.chk' file content is newer than local",
    args={
        "basedir": "str",
        "compress": "bool",
        "conn_timeout": "str",
        "excludes": "list",
        "extra_opts": "list",
        "includes": "list",
        "opts": "list",
        "proxy": "str",
        "retries": "str",
        "uri": "str",
        "usersync": "bool",
    },
)
class rsync_timestamp_syncer(Syncer):
    __slots__ = ("last_timestamp",)

    forcable = True
    forward_sync_delay = 25 * 60  # 25 minutes
    negative_sync_delay = 60 * 60  # 60 minutes

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.last_timestamp = self.current_timestamp()

    def current_timestamp(self, path=None):
        """
        :param path: override the default path for the timestamp to read
        :return: seconds since the epoch, or None if missing or malformed
        """
        if path is None:
            path = pjoin(self.basedir, "metadata", "timestamp.chk")
        try:
            with open(path) as f:
                date = parsedate_to_datetime(f.read().strip())
            # "-0000" means UTC with the zone unknown, and parses as naive
            return date.replace(tzinfo=date.tzinfo or UTC).timestamp()
        except (FileNotFoundError, NotADirectoryError):
            return None
        except (TypeError, ValueError):
            # malformed timestamp
            return None

    def _sync_timestamp(self, path, verbosity):
        """Fetch the remote timestamp file to ``path``.

        The same connection settings (rsh, proxy, options, user) are used as
        for the full sync.
        """
        syncer = copy.copy(self)
        with syncer.__allow_mutation__():
            syncer.basedir = path
            syncer.uri = pjoin(self.uri, "metadata", "timestamp.chk")
            syncer.excludes = syncer.includes = []
            try:
                return Syncer._sync(syncer, verbosity)
            except base.SyncError:
                return False

    def _sync(self, verbosity, force=False) -> bool:
        doit = force or self.last_timestamp is None
        ret = False
        try:
            if not doit:
                # try to sync the timestamp file to check the delta
                with tempfile.NamedTemporaryFile() as new_timestamp:
                    timestamp_path = new_timestamp.name
                    ret = self._sync_timestamp(timestamp_path, verbosity)
                    remote = self.current_timestamp(timestamp_path) if ret else None
                    if remote is None:
                        doit = True
                    else:
                        delta = remote - self.last_timestamp
                        if delta >= 0:
                            doit = delta > self.forward_sync_delay
                        else:
                            doit = -delta > self.negative_sync_delay
            if not doit:
                return True
            ret = super()._sync(verbosity)
            # force a reset of the timestamp
            with self.__allow_mutation__():
                self.last_timestamp = self.current_timestamp()
        finally:
            if not ret:
                # ensure the timestamp is back to the old
                try:
                    timestamp_path = pjoin(self.basedir, "metadata", "timestamp.chk")
                    if self.last_timestamp is None:
                        os.remove(timestamp_path)
                    else:
                        with open(timestamp_path, "w") as f:
                            f.write(
                                time.strftime(
                                    "%a, %d %b %Y %H:%M:%S +0000",
                                    time.gmtime(self.last_timestamp),
                                )
                            )
                except OSError:
                    pass  # don't care...
        return ret
