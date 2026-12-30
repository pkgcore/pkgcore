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
                configurables.Definition(f, "blah", "f", args={var: "str"})

        for s in configurables.Definition.type_primitives:
            configurables.Definition(f, "blah", "f", args={"x": s})

        for s in ("ref", "refs", "lazy_ref", "lazy_refs"):
            configurables.Definition(f, "blah", "f", args={"x": f"{s}:asdf"})
            with pytest.raises(errors.TypeDefinitionError):
                # bare `ref:` for example
                configurables.Definition(f, "blah", "f", args={"x": s})
            with pytest.raises(errors.TypeDefinitionError):
                # bare `ref:` for example
                configurables.Definition(f, "blah", "f", args={"x": f"{s}:"})
            with pytest.raises(errors.TypeDefinitionError):
                # bare `ref:` for example
                configurables.Definition(f, "blah", "f", args={"x": f"{s}:x:"})

    @pytest.mark.parametrize("name", ("x/", "1s", "x.y", "x#", ""))
    def test_arg_name_validation(self, name):
        with pytest.raises(errors.TypeDefinitionError):
            configurables.Definition(lambda: None, "test", "test", {name: "str"})

    @pytest.mark.parametrize("typename", ("x/", "1s", "x.y", "x#", ""))
    def test_typename_validation(self, typename):
        with pytest.raises(errors.TypeDefinitionError):
            configurables.Definition(lambda: None, typename, "asdf")

    @pytest.mark.parametrize(
        "register_func",
        (configurables.Definition.from_decorator, configurables.register),
        ids=("classmethod", "module"),
    )
    def test_register(self, register_func, protect_configurables_registry):
        @register_func("blah", "f", args={"x": "bool"})
        def f(): ...

        d = configurables.get_definition(f)
        assert d.typename == "blah"
        assert d.args == {"x": "bool"}

    def test_required(self):
        with pytest.raises(errors.TypeDefinitionError):
            configurables.Definition(
                lambda: None, "blah", "blah", args={}, required=("x",)
            )

    def test_python_fqdn(self):
        d = configurables.Definition(
            self.__class__,
            "test",
            "blah",
        )
        assert d.python_fqdn == f"{self.__class__.__module__}.{self.__class__.__name__}"
        assert (
            configurables.Definition(
                self.__class__, "test", "blah", python_fqdn="override"
            ).python_fqdn
            == "override"
        )


class TestRegistry:
    entry1 = configurables.Definition(lambda: None, "test", "entry1")
    entry2 = configurables.Definition(lambda: None, "test", "entry2")
    entry3 = configurables.Definition(lambda: None, "test", "entry3")

    @pytest.fixture
    def registry(self, monkeypatch):
        registry = configurables._Registry()
        registry.register(self.entry1)
        monkeypatch.setattr(
            configurables,
            "import_submodules_of",
            lambda *args, **kwargs: registry.register(self.entry2),
        )
        return registry

    def test_basics(self, registry):
        # known keys don't need the load; unknown ones do.
        assert "test::entry1" in registry
        assert not registry._authorative
        # entry2 being unknown....
        assert "test::entry2" in registry
        assert registry._authorative

        assert registry["test::entry2"] is self.entry2
        assert set(registry) == {"test::entry1", "test::entry2"}
        assert len(registry) == 2
        with pytest.raises(TypeError):
            del registry["test::entry1"]

    def test_register(self, registry):
        # we're registering something that wouldn't be autoloaded.
        assert not registry._authorative
        registry.register(self.entry3)
        assert not registry._authorative
        assert registry["test::entry3"] is self.entry3
        assert not registry._authorative

        # verify registry ignores if an exact item is registered.
        registry.register(self.entry1)
        assert registry["test::entry1"] is self.entry1

    def test_register_conflict(self, registry):
        override = configurables.Definition(lambda: None, "test", "entry1")
        with pytest.raises(errors.TypeDefinitionError, match="'test::entry1'"):
            registry.register(override)
        assert registry["test::entry1"] is self.entry1

    def test_load_all(self, monkeypatch):
        registry = configurables._Registry()

        def fake_import(*args, **kwargs):
            registry.register(self.entry1)
            registry.register(self.entry2)

        monkeypatch.setattr(configurables, "import_submodules_of", fake_import)
        registry._load_all()
        assert dict(registry.items()) == {
            "test::entry1": self.entry1,
            "test::entry2": self.entry2,
        }
        assert registry._authorative
