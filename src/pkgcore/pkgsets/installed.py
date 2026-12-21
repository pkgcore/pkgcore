__all__ = ("Installed", "VersionedInstalled")

import operator

from ..config.hint import configurable
from ..restrictions import packages, values


class _Base:
    """Base for Installed and VersionedInstalled."""

    def __init__(self, vdb):
        self.vdbs = vdb

    def __iter__(self):
        restrict = packages.PackageRestriction(
            "package_is_real", values.EqualityMatch(True)
        )
        for repo in self.vdbs:
            for pkg in repo.itermatch(restrict):
                yield self.getter(pkg)


@configurable(
    typename="pkgset", types={"vdb": "refs:repo"}, positional=["vdb"], required=["vdb"]
)
class Installed(_Base):
    """Set of packages holding slotted atoms of all installed packages."""

    getter = operator.attrgetter("slotted_atom")


@configurable(
    typename="pkgset", types={"vdb": "refs:repo"}, positional=["vdb"], required=["vdb"]
)
class VersionedInstalled(_Base):
    """Set of packages holding versioned atoms of all installed packages."""

    getter = operator.attrgetter("versioned_atom")
