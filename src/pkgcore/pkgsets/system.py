"""
system pkgset based off of profile system collapsing
"""

__all__ = ("SystemSet",)

from ..config.configurables import register


@register(
    "pkgset",
    "system",
    doc="Gentoo standard system set defined by the given profile",
    args={"profile": "ref:profile"},
    required=["profile"],
)
class SystemSet:
    """Set of packages defined by the selected profile."""

    def __init__(self, profile):
        self.system = frozenset(profile.system)

    def __iter__(self):
        yield from self.system
