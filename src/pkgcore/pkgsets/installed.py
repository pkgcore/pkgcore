__all__ = ("Installed", "VersionedInstalled")

import operator

from ..config.configurables import register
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


@register("pkgset", args={"vdb": "refs:repo"}, required=["vdb"])
class Installed(_Base):
    """Set of packages holding slotted atoms of all installed packages."""

    getter = operator.attrgetter("slotted_atom")


@register("pkgset", args={"vdb": "refs:repo"}, required=["vdb"])
class VersionedInstalled(_Base):
    """Set of packages holding versioned atoms of all installed packages."""

    getter = operator.attrgetter("versioned_atom")
