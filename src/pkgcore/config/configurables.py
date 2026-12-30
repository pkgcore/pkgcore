"""Tooling for annotating python callables so they can be used by the config system."""

__all__ = ("Definition", "register")

import importlib
import typing
from collections.abc import Mapping

from snakeoil.klass import GenericEquality, get_attrs_of
from snakeoil.klass.immutable import Simple
from snakeoil.mappings import ImmutableDict
from snakeoil.python_namespaces import import_submodules_of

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
    """

    __slots__ = (
        "_name",
        "allow_unknowns",
        "args",
        "callable",
        "doc",
        "python_fqdn",
        "required",
        "typename",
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
        "passthrough",  # this is an internal type; it's used by some code to pass data in a way that config formats on disk can't represent
        "str",
    )

    def __init__(
        self,
        callable: typing.Callable,
        typename: str,
        name: str,
        args: Mapping[str, str] | None = {},
        required: typing.Sequence[str] = (),
        doc: str | None = None,
        allow_unknowns: bool = False,
        python_fqdn: str | None = None,
    ):
        self.callable = callable
        self.typename = typename
        self.args = ImmutableDict(args if args is not None else {})
        self.required = tuple(required)
        self.doc = doc
        self.allow_unknowns = allow_unknowns
        if python_fqdn is None:
            python_fqdn = f"{self.callable.__module__}.{self.callable.__name__}"
        self.python_fqdn = python_fqdn
        self._name = name

        if not typename.isidentifier():
            raise errors.TypeDefinitionError(
                f"typeame must be a valid python identifier: {typename!r}"
            )

        if not name.isidentifier():
            raise errors.TypeDefinitionError(
                f"name must be a valid python identifier: {name!r}"
            )

        if disallowed := set(self.args).intersection(("class", "inherit", "default")):
            raise errors.TypeDefinitionError(
                f"the following var(s) are not allowed in types: {', '.join(sorted(disallowed))}"
            )

        if missing := set(self.required).difference(self.args):
            raise errors.TypeDefinitionError(
                f"required specifies args {', '.join(sorted(missing))} which are not defined in types"
            )

        for k, v in self.args.items():
            if not k.isidentifier():
                raise errors.TypeDefinitionError(
                    f"arg {k!r} must be a valid python keyword: {v!r}"
                )

            if v in self.type_primitives:
                continue
            l = v.split(":")
            if l[0] not in ("ref", "refs", "lazy_ref", "lazy_refs"):
                raise errors.TypeDefinitionError(
                    f"arg {k!r} has an unsupported value type: {v!r}; supported is {self.type_primitives!r}, or using refs"
                )
            elif len(l) != 2 or not l[1]:
                raise errors.TypeDefinitionError(
                    f"arg {k!r} reference must in the form of `ref:<type>`: {v!r}"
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
            Registry.register(o)  # type: ignore
            return invokable

        return inner

    @property
    def requires_global_config(self) -> bool:
        return any(v == "global_config" for v in self.args.values())

    @property
    def name(self) -> str:
        if self._name is not None:
            return f"{self.typename}::{self._name}"
        return self.python_fqdn

    def __repr__(self):
        s = ", ".join(
            f"{name}={val!r}"
            for name, val in get_attrs_of(self)
            if name not in ("callable", "typename", "name")
        )
        return f"{self.__class__.__name__}({self.callable!r}, {self.typename!r}, {self.name!r}{s})"


register = Definition.from_decorator


class _Registry(Mapping[str, Definition]):
    __slots__ = ("_authorative", "_data")

    _data: dict[str, Definition]
    _authorative: bool

    registry_namespace = "pkgcore"
    registry_ignore_namespace = ("pkgcore.test",)

    def __init__(self) -> None:
        self._data = {}
        self._authorative = False

    def register(self, thing: Definition) -> None:
        name = thing.name
        if (existing := self._data.setdefault(name, thing)) is not thing:
            raise errors.TypeDefinitionError(
                f"a configurable is already registered for key {name!r}: {existing.callable}"
            )

    def __getitem__(self, key: str) -> Definition:
        if (item := self._data.get(key)) is not None:
            return item
        self._load_all()
        return self._data[key]

    def _load_all(self) -> None:
        if self._authorative:
            return

        mod = importlib.import_module(self.registry_namespace)

        import_submodules_of(mod, dont_import=self.registry_ignore_namespace)
        self._authorative = True

    def __iter__(self) -> typing.Iterator[str]:
        self._load_all()
        return iter(self._data)

    def __len__(self) -> int:
        self._load_all()
        return len(self._data)

    def __contains__(self, key: object) -> bool:
        if key in self._data:
            return True
        elif self._authorative:
            return False
        self._load_all()
        return key in self._data


Registry = _Registry()
