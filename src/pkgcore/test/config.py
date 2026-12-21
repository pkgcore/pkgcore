"""test helpers for configurables."""

__all__ = ("assert_config_type",)

import typing

from ..config.basics import ConfigType
from ..config.hint import configurable


def assert_config_type(obj: typing.Callable, **expected: typing.Any) -> None:
    """assert the full config API of obj, hint and introspection, is the shape given via expected"""
    actual = ConfigType(obj)

    # transfer doc across, since duplicating the doc in the tests is annoying.
    @configurable(doc=actual.doc, authorative=True, **expected)
    def target():
        pass

    assert actual == ConfigType(target)
