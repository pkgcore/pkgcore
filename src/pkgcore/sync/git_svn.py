__all__ = ("git_svn_syncer",)


from ..config.configurables import register
from . import base


@register(
    typename="syncer",
    types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
)
class git_svn_syncer(base.VcsSyncer):
    binary = "git"

    supported_uris = (
        ("git+svn://", 10),
        ("git+svn+", 10),
    )

    @staticmethod
    def parse_uri(raw_uri):
        if not raw_uri.startswith("git+svn+") and not raw_uri.startswith("git+svn://"):
            raise base.UriError(raw_uri, "doesn't start with git+svn+ nor git+svn://")
        if raw_uri.startswith("git+svn+"):
            if raw_uri.startswith("git+svn+:"):
                raise base.UriError(
                    raw_uri, "need to specify the sub protocol if using git+svn+"
                )
            return raw_uri[8:]
        return raw_uri[4:]

    def _initial_pull(self):
        return [self.binary_path, "svn", "clone", self.uri, self.basedir]

    def _update_existing(self):
        return [self.binary_path, "svn", "rebase"]
