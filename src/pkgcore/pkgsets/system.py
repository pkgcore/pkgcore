"""
system pkgset based off of profile system collapsing
"""

__all__ = ("SystemSet",)

from ..config.hint import configurable


@configurable(
    typename="pkgset",
    types={"profile": "ref:profile"},
    positional=["profile"],
    required=["profile"],
)
class SystemSet:
    """Set of packages defined by the selected profile."""

    def __init__(self, profile):
        self.system = frozenset(profile.system)

    def __iter__(self):
        yield from self.system
