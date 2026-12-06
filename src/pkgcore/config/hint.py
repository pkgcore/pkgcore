"""Tooling for annotating configurable callables so it's usable by config."""

__all__ = ("ConfigHint", "configurable")

import typing


class ConfigHint:
    """Declares how a callable is configured.

    Set as the callable's ``pkgcore_config_type`` attribute, directly or with
    :func:`configurable`.  Anything not declared is introspected from the
    callable's signature, unless ``authorative`` is set.

    :ivar types: dict mapping argument names to type strings.
    :ivar positional: arguments passed positionally.
    :ivar required: arguments a section must set.
    :ivar typename: the type the object is available as, as in
        ``objects.<typename>``.  repo, for example.
    :ivar doc: description of the type, overriding the callable's docstring.
    :ivar allow_unknowns: accept settings not in ``types``, as strings.  This is rarely used, it's
        relevant to things like env variables to pass.
    :ivar authorative: the hint is complete; skip introspection.
    :ivar requires_config: name of an argument that receives the config
        manager instead of a setting.
    :ivar raw_class: instantiation returns the callable itself, uncalled.
    """

    types: dict[str, str]
    positional: tuple[str, ...]
    required: tuple[str, ...]
    typename: str | None
    allow_unknowns: bool
    authorative: bool
    requires_config: bool
    raw_class: bool

    # be aware this is used in clone
    __slots__ = (
        "allow_unknowns",
        "authorative",
        "doc",
        "positional",
        "raw_class",
        "required",
        "requires_config",
        "typename",
        "types",
    )

    def __init__(
        self,
        types: dict[str, str] | None = None,
        positional: typing.Sequence[str] | None = None,
        required: typing.Sequence[str] | None = None,
        doc: str | None = None,
        typename: str | None = None,
        allow_unknowns: bool = False,
        authorative: bool = False,
        requires_config: bool = False,
        raw_class: bool = False,
    ) -> None:
        self.types = types or {}
        self.positional = tuple(positional or [])
        self.required = tuple(required or [])
        self.typename = typename
        self.allow_unknowns = allow_unknowns
        self.doc = doc
        self.authorative = authorative
        self.requires_config = requires_config
        self.raw_class = raw_class

    def clone(self, **kwds: typing.Any) -> "ConfigHint":
        """return a copy of this ConfigHint with the given kwds overrides"""
        new_kwds = {}
        for attr in self.__slots__:
            new_kwds[attr] = kwds.pop(attr, getattr(self, attr))
        if kwds:
            raise TypeError(f"unknown type overrides: {kwds!r}")
        return self.__class__(**new_kwds)


def configurable(**kwargs):
    """Decorator setting a :class:`ConfigHint` built from ``kwargs`` as the
    callable's ``pkgcore_config_type``."""
    hint = ConfigHint(**kwargs)

    def decorator(original):
        original.pkgcore_config_type = hint
        return original

    return decorator
