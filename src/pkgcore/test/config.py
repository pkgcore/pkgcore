"""test helpers for configurables."""

__all__ = ("assert_config_def",)

import typing

from ..config.configurables import Definition, get_definition


def assert_config_def(
    obj: typing.Callable, typename: str, **expected: typing.Any
) -> None:
    """assert the full config API of obj, hint and introspection, is the shape given via expected"""
    actual_def = get_definition(obj)

    other_def = Definition(
        actual_def.callable, typename, actual_def._name, doc=actual_def.doc, **expected
    )
    assert actual_def == other_def
