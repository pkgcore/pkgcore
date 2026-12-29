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
                configurables.Definition(f, "blah", args={var: "str"})

        for s in configurables.Definition.type_primitives:
            configurables.Definition(f, "blah", args={"x": s})

        for s in ("ref", "refs", "lazy_ref", "lazy_refs"):
            configurables.Definition(f, "blah", args={"x": f"{s}:asdf"})
            with pytest.raises(errors.TypeDefinitionError):
                # bare `ref:` for example
                configurables.Definition(f, "blah", args={"x": s})
            with pytest.raises(errors.TypeDefinitionError):
                # bare `ref:` for example
                configurables.Definition(f, "blah", args={"x": f"{s}:"})
            with pytest.raises(errors.TypeDefinitionError):
                # bare `ref:` for example
                configurables.Definition(f, "blah", args={"x": f"{s}:x:"})

    @pytest.mark.parametrize(
        "register_func",
        (configurables.Definition.from_decorator, configurables.register),
        ids=("classmethod", "module"),
    )
    def test_register(self, register_func, protect_configurables_registry):
        @register_func("blah", args={"x": "bool"})
        def f(): ...

        d = configurables.get_definition(f)
        assert d.typename == "blah"
        assert d.args == {"x": "bool"}

    def test_required(self):
        with pytest.raises(errors.TypeDefinitionError):
            configurables.Definition(lambda: None, "blah", args={}, required=("x",))


class TestRegistry:
    entry1 = configurables.Definition(lambda: None, "entry1")
    entry2 = configurables.Definition(lambda: None, "entry2")
    entry3 = configurables.Definition(lambda: None, "entry3")

    @pytest.fixture
    def registry(self, monkeypatch):
        registry = configurables._Registry()
        registry.register("entry1", self.entry1)
        monkeypatch.setattr(
            configurables,
            "import_submodules_of",
            lambda *args, **kwargs: registry.register("entry2", self.entry2),
        )
        return registry

    def test_basics(self, registry):
        # known keys don't need the load; unknown ones do.
        assert "entry1" in registry
        assert not registry._authorative
        # entry2 being unknown....
        assert "entry2" in registry
        assert registry._authorative

        assert registry["entry2"] is self.entry2
        assert set(registry) == {"entry1", "entry2"}
        assert len(registry) == 2
        with pytest.raises(TypeError):
            del registry["entry1"]

    def test_register(self, registry):
        # we're registering something that wouldn't be autoloaded.
        assert not registry._authorative
        registry.register("entry3", self.entry3)
        assert not registry._authorative
        assert registry["entry3"] is self.entry3
        assert not registry._authorative

    def test_register_conflict(self, registry):
        with pytest.raises(errors.TypeDefinitionError, match="'entry1'"):
            registry.register("entry1", self.entry2)
        assert registry["entry1"] is self.entry1

    def test_load_all(self, monkeypatch):
        registry = configurables._Registry()

        def fake_import(*args, **kwargs):
            registry.register("entry1", self.entry1)
            registry.register("entry2", self.entry2)

        monkeypatch.setattr(configurables, "import_submodules_of", fake_import)
        registry._load_all()
        assert dict(registry.items()) == {"entry1": self.entry1, "entry2": self.entry2}
        assert registry._authorative
