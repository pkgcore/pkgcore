"""Tooling for annotating configurable callables so it's usable by config."""

__all__ = ("Definition", "register")

import typing
from collections.abc import Mapping

from snakeoil.klass import GenericEquality
from snakeoil.klass.immutable import Simple

from pkgcore._internal import deprecated

from . import errors


def get_definition(obj) -> "Definition":
    if (definition := getattr(obj, "pkgcore_config_hint", None)) is not None:
        return definition
    raise errors.TypeDefinitionError(f"{obj} is not a registered configurable")


type T = typing.TypeVar

# enforce this at types checking time.
type_names = ("list", "str", "bool", "int")


class Definition(Simple, GenericEquality):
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

    __slots__ = (
        "allow_unknowns",
        "authorative",
        "callable",
        "doc",
        "positional",
        "raw_class",
        "required",
        "requires_config",
        "typename",
        "types",
    )

    __attr_comparison__ = __slots__

    deprecated.code_directive(
        "convert Definition.typing to immutable post snakeoil merge, when mappings are converted to generics.  Also remove __slots__ redundancy, and add a snakeoil shim that can calculate it.",
        removal_in=(0, 13, 0),
    )

    def __init__(
        self,
        invokable: typing.Callable,
        typename: str,
        types: Mapping[str, str] | None = {},
        positional: tuple[str, ...] = (),
        required: tuple[str, ...] = (),
        doc: str | None = None,
        allow_unknowns: bool = False,
        requires_config: bool = False,
        raw_class: bool = False,
        authorative: bool = True,
    ):
        self.callable = invokable
        self.typename = typename
        self.types = types if types is not None else {}
        self.positional = tuple(positional)
        self.required = tuple(required)
        self.doc = doc
        self.allow_unknowns = allow_unknowns
        self.requires_config = requires_config
        self.raw_class = raw_class
        self.authorative = authorative

        if disallowed := set(self.types).intersection(("class", "inherit", "default")):
            raise errors.TypeDefinitionError(
                f"the following var(s) are not allowed in types: {', '.join(sorted(disallowed))}"
            )

        for var in self.positional:
            if var not in self.required and var != self.requires_config:
                raise errors.TypeDefinitionError(
                    f"{var!r} is in positionals but not in required"
                )

    @classmethod
    def from_decorator[**P, T](
        cls: typing.Callable[typing.Concatenate[typing.Any, P], object],
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> typing.Callable[[T], T]:
        # The odd cls annotation is used to unpack the __init__ signature so invokable isn't
        # exposed through the annotations of this method; this is the only way to do this
        # as of py3.15.
        def inner(invokable: T) -> T:
            o = cls(invokable, *args, **kwargs)
            invokable.pkgcore_config_hint = o  # pyright: ignore[reportAttributeAccessIssue]
            return invokable

        return inner


register = Definition.from_decorator
