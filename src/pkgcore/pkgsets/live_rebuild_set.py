"""A pkgset hack to provide a live-rebuild equivalent.

Note: HACK. Quick proof of concept, could do with cleaning up.
"""

from ..config.configurables import register
from ..repository.util import RepositoryGroup
from .installed import VersionedInstalled


@register(
    "pkgset",
    "installed_eclass_consumer",
    doc="The set of installed packages that used the given eclasses",
    args={"eclasses": "list", "repos": "refs:repo", "vdb": "refs:repo"},
    required=["vdb", "repos", "eclasses"],
)
class EclassConsumerSet(VersionedInstalled):
    def __init__(self, vdb, repos, eclasses):
        VersionedInstalled.__init__(self, vdb)
        self.repos = RepositoryGroup(repos)
        self.eclasses = frozenset(eclasses)

    def __iter__(self):
        for atom in VersionedInstalled.__iter__(self):
            pkgs = self.repos.match(atom)
            if not pkgs:
                # pkg is installed but no longer in any repo, just ignore it.
                continue
            assert len(pkgs) == 1, f"I do not know what I am doing: {pkgs}"
            pkg = pkgs[0]
            if self.eclasses.isdisjoint(pkg.data.get("_eclasses_", ())):
                yield atom
