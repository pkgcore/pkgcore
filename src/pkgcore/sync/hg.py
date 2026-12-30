__all__ = ("Syncer",)


from ..config.configurables import register
from . import base


@register(
    "syncer",
    "hg",
    args=base.ExternalSyncer._common_config_args,
)
class Syncer(base.VcsSyncer):
    __slots__ = ()

    binary = "hg"

    supported_uris = (
        ("hg+", 5),
        ("mercurial+", 5),
    )

    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if uri.startswith("hg+"):
            return uri[3:]
        elif uri.startswith("mercurial+"):
            return uri[len("mercurial+") :]
        raise base.UriError(uri, "doesn't start with hg+ nor mercurial+")

    def _initial_pull(self):
        return [self.binary_path, "clone", self.uri, self.basedir]

    def _update_existing(self):
        # uri may not be set... happens when autodetecting.
        if not self.uri.strip("/"):
            return [self.binary_path, "pull"]
        return [self.binary_path, "pull", "-u", self.uri]
