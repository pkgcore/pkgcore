import pytest

from pkgcore.config import configurables, errors


def test_get_definition():
    from pkgcore.ebuild.repository import tree

    assert configurables.get_definition(tree) is tree.pkgcore_config_hint  # type: ignore


class TestDefinition:
    def test_invalid_config_types(self):
        """Assert that names taken by sections, aren't used"""

        def f(): ...

        for var in ("class", "inherit", "default"):
            with pytest.raises(errors.TypeDefinitionError):
                configurables.Definition(f, "blah", types={var: "str"})

    @pytest.mark.parametrize(
        "register_func",
        (configurables.Definition.from_decorator, configurables.register),
        ids=("classmethod", "module"),
    )
    def test_register(self, register_func):
        @register_func("blah", types={"x": "bool"})
        def f(): ...

        d = configurables.get_definition(f)
        assert d.typename == "blah"
        assert d.types == {"x": "bool"}
