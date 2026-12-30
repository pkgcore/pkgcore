__all__ = ("git_svn_syncer",)


from ..config.configurables import register
from . import base


@register(
    "syncer",
    "git_svn_syncer",
    args=base.ExternalSyncer._common_config_args,
)
class git_svn_syncer(base.VcsSyncer):
    binary = "git"

    supported_uris = (
        ("git+svn://", 10),
        ("git+svn+", 10),
    )

    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if not uri.startswith("git+svn+") and not uri.startswith("git+svn://"):
            raise base.UriError(uri, "doesn't start with git+svn+ nor git+svn://")
        if uri.startswith("git+svn+"):
            if uri.startswith("git+svn+:"):
                raise base.UriError(
                    uri, "need to specify the sub protocol if using git+svn+"
                )
            return uri[8:]
        return uri[4:]

    def _initial_pull(self):
        return [self.binary_path, "svn", "clone", self.uri, self.basedir]

    def _update_existing(self):
        return [self.binary_path, "svn", "rebase"]
