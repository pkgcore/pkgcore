__all__ = ("Syncer",)


from ..config.configurables import register
from . import base


@register(
    "syncer",
    "bzr",
    args=base.ExternalSyncer._common_config_args,
)
class Syncer(base.VcsSyncer):
    __slots__ = ()

    binary = "bzr"

    supported_uris = (("bzr+", 5),)

    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if not uri.startswith("bzr+"):
            raise base.UriError(uri, "doesn't start with bzr+")
        return uri[4:]

    def _initial_pull(self):
        return [self.binary_path, "branch", self.uri, self.basedir]

    def _update_existing(self):
        return [self.binary_path, "pull", self.uri]
