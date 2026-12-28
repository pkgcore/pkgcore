"""test helpers for configurables."""

__all__ = ("assert_config_type",)

import typing

from ..config.configurables import get_definition, register


def assert_config_type(obj: typing.Callable, **expected: typing.Any) -> None:
    """assert the full config API of obj, hint and introspection, is the shape given via expected"""
    actual_def = get_definition(obj)

    other = register(
        doc=actual_def.doc, authorative=actual_def.authorative, **expected
    )(actual_def.callable)
    other_def = get_definition(other)

    assert actual_def == other_def
