"""Tooling for annotating python callables so they can be used by the config system."""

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


class Definition(Simple, GenericEquality):
    """Declares how a callable is invoked by the config subsystem.


    :ivar callable: the python object to invoke.  This must be able
        to take all types values passed to it as keywords.
    :ivar typename: the type the object is available as, as in
        ``objects.<typename>``.  repo, for example.
    :ivar types: dict mapping argument names to type strings.
    :ivar required: arguments a section must set.
    :ivar doc: description of the type, overriding the callable's docstring.
    :ivar allow_unknowns: accept settings not in ``types``, as strings.  This is rarely used, it's
        relevant to things like env variables to pass.
    :ivar authorative: the hint is complete; skip introspection.
    :ivar raw_class: instantiation returns the callable itself, uncalled.
    """

    __slots__ = (
        "allow_unknowns",
        "authorative",
        "callable",
        "doc",
        "raw_class",
        "required",
        "typename",
        "types",
    )

    __attr_comparison__ = __slots__

    deprecated.code_directive(
        "convert Definition.typing to immutable post snakeoil merge, when mappings are converted to generics.  Also remove __slots__ redundancy, and add a snakeoil shim that can calculate it.",
        removal_in=(0, 13, 0),
    )

    # enforce this at types checking time.
    type_primitives = (
        "bool",
        "callable",  # remove this; this comes from some hacks used with injecting glue sections.
        "global_config",  # see central.py ; this should be encapsulated better.
        "int",
        "list",
        "str",
    )

    def __init__(
        self,
        invokable: typing.Callable,
        typename: str,
        types: Mapping[str, str] | None = {},
        required: tuple[str, ...] = (),
        doc: str | None = None,
        allow_unknowns: bool = False,
        raw_class: bool = False,
        authorative: bool = True,
    ):
        self.callable = invokable
        self.typename = typename
        self.types = types if types is not None else {}
        self.required = tuple(required)
        self.doc = doc
        self.allow_unknowns = allow_unknowns
        self.raw_class = raw_class
        self.authorative = authorative

        if disallowed := set(self.types).intersection(("class", "inherit", "default")):
            raise errors.TypeDefinitionError(
                f"the following var(s) are not allowed in types: {', '.join(sorted(disallowed))}"
            )

        if missing := set(self.required).difference(self.types):
            raise errors.TypeDefinitionError(
                f"required specifies args {', '.join(sorted(missing))} which are not defined in types"
            )

        for k, v in self.types.items():
            if v in self.type_primitives:
                continue
            l = v.split(":")
            if l[0] not in ("ref", "refs", "lazy_ref", "lazy_refs"):
                raise errors.TypeDefinitionError(
                    f"types var {k!r} has an unsupported value type: {v!r}; supported is {self.type_primitives!r}, or using refs"
                )
            elif len(l) != 2 or not l[1]:
                raise errors.TypeDefinitionError(
                    f"type {k!r} reference must in the form of `ref:<type>`: {v!r}"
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

    @property
    def requires_global_config(self) -> bool:
        return any(v == "global_config" for v in self.types.values())


register = Definition.from_decorator
