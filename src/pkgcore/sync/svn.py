__all__ = ("Syncer",)

import os

from ..config.configurables import register
from . import base


@register(
    "syncer",
    "svn",
    args=base.ExternalSyncer._common_config_args,
)
class Syncer(base.ExternalSyncer):
    __slots__ = ()

    binary = "svn"

    supported_uris = (
        ("svn://", 5),
        ("svn+", 5),
    )

    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if uri.startswith("svn://"):
            return uri
        elif uri.startswith("http+svn://"):
            return uri[5:]
        elif uri.startswith("https+svn://"):
            return uri[6:]
        elif uri.startswith("svn+"):
            if uri.startswith("svn+:"):
                raise base.UriError(uri, "svn+:// isn't valid")
            return uri[4:]
        else:
            raise base.UriError(uri, "protocol unknown")
        return uri

    def _sync(self, verbosity, force=False):
        uri = self.uri
        if uri.startswith("svn+http://"):
            uri = uri.replace("svn+http://", "http://")
        elif uri.startswith("svn+https://"):
            uri = uri.replace("svn+https://", "https://")
        if not os.path.exists(self.basedir):
            return 0 == self._spawn_interactive(
                [self.binary_path, "co", uri, self.basedir]
            )
        return 0 == self._spawn_interactive(
            [self.binary_path, "update"],
            cwd=self.basedir,
        )
