__all__ = ("Syncer",)


from ..config.configurables import register
from . import base


@register(
    "syncer",
    "git",
    args=base.ExternalSyncer._common_config_args,
)
class Syncer(base.VcsSyncer):
    __slots__ = ()

    binary = "git"

    supported_uris = (
        ("git://", 5),
        ("git+", 5),
        ("git@", 5),
    )

    supported_protocols = ("http://", "https://", "git://", "git@")
    supported_exts = (".git",)

    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if not uri.startswith("git+") and not uri.startswith("git://"):
            if uri.startswith(cls.supported_protocols) and uri.endswith(
                cls.supported_exts
            ):
                return uri
            raise base.UriError(uri, "doesn't start with git+ or git://")
        if uri.startswith("git+"):
            if uri.startswith("git+:"):
                raise base.UriError(
                    uri, "need to specify the sub protocol if using git+"
                )
            return uri[4:]
        return uri

    def _initial_pull(self):
        return [self.binary_path, "clone", self.uri, self.basedir]

    def _update_existing(self):
        return [self.binary_path, "pull"]
