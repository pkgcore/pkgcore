__all__ = ("svn_syncer",)

import os

from ..config.configurables import register
from . import base


@register(
    typename="syncer",
    types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
)
class svn_syncer(base.ExternalSyncer):
    binary = "svn"

    supported_uris = (
        ("svn://", 5),
        ("svn+", 5),
    )

    @staticmethod
    def parse_uri(raw_uri):
        if raw_uri.startswith("svn://"):
            return raw_uri
        elif raw_uri.startswith("http+svn://"):
            return raw_uri[5:]
        elif raw_uri.startswith("https+svn://"):
            return raw_uri[6:]
        elif raw_uri.startswith("svn+"):
            if raw_uri.startswith("svn+:"):
                raise base.UriError(raw_uri, "svn+:// isn't valid")
            return raw_uri[4:]
        else:
            raise base.UriError(raw_uri, "protocol unknown")
        return raw_uri

    def _sync(self, verbosity):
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
