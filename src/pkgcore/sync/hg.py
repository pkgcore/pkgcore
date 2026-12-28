__all__ = ("hg_syncer",)


from ..config.configurables import register
from . import base


@register(
    typename="syncer",
    types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
)
class hg_syncer(base.VcsSyncer):
    binary = "hg"

    supported_uris = (
        ("hg+", 5),
        ("mercurial+", 5),
    )

    @staticmethod
    def parse_uri(raw_uri):
        if raw_uri.startswith("hg+"):
            return raw_uri[3:]
        elif raw_uri.startswith("mercurial+"):
            return raw_uri[len("mercurial+") :]
        raise base.UriError(raw_uri, "doesn't start with hg+ nor mercurial+")

    def _initial_pull(self):
        return [self.binary_path, "clone", self.uri, self.basedir]

    def _update_existing(self):
        # uri may not be set... happens when autodetecting.
        if not self.uri.strip("/"):
            return [self.binary_path, "pull"]
        return [self.binary_path, "pull", "-u", self.uri]
