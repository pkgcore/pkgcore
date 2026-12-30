__all__ = ("Syncer",)

from ..config.configurables import register
from . import base


@register(
    "syncer",
    "darcs",
    args=base.ExternalSyncer._common_config_args,
)
class Syncer(base.VcsSyncer):
    __slots__ = ()

    binary = "darcs"

    supported_uris = (("darcs+", 5),)

    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if not uri.startswith("darcs+"):
            raise base.UriError(uri, "doesn't start with darcs+")
        return uri[6:]

    def _initial_pull(self):
        return [self.binary_path, "clone", self.uri, self.basedir]

    def _update_existing(self):
        return [self.binary_path, "pull", self.uri]
