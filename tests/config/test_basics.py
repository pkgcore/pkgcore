import pytest

from pkgcore.config import basics, central, configurables, errors
from pkgcore.config.configurables import register
from pkgcore.test.config import assert_config_type


def passthrough(*args, **kwargs):
    return args, kwargs


# the docstrings aren't part of the test, but using 'pass' instead
# makes trial's --coverage complain about them.


def argsfunc(*args):
    """Function taking a variable number of arguments."""


def kwargsfunc(**kwargs):
    """Function taking keyword arguments."""


def nonopt(one, two):
    """Function taking two non-optional args."""


def alltypes(alist=(), astr="astr", abool=True, aref=object(), anint=3, along=3):
    """Function taking lots of kinds of args."""


class TestConfigSection:
    def test_section_ref_collapse(self):
        # Silly testcase just to make something drop off the --coverage radar.
        ref = basics.LazySectionRef(None, "ref:foon")
        pytest.raises(NotImplementedError, ref._collapse)
        pytest.raises(NotImplementedError, ref.collapse)
        pytest.raises(NotImplementedError, ref.instantiate)

    def test_basics(self):
        with pytest.raises(TypeError):
            _ = basics.ConfigSection()


class TestDictConfigSection:
    def test_misc(self):
        def convert(central, value, arg_type):
            return central, value, arg_type

        section = basics.DictConfigSection(convert, {"list": [1, 2]})
        assert "foo" not in section
        assert "list" in section
        assert ["list"] == list(section.keys())
        assert (None, [1, 2], "spoon") == section.render_value(None, "list", "spoon")

    def test_failure(self):
        def fail(central, value, arg_type):
            raise errors.ConfigurationError("fail")

        section = basics.DictConfigSection(fail, {"list": [1, 2]})
        with pytest.raises(errors.ConfigurationError):
            section.render_value(None, "list", "spoon")


class TestConvertString:
    def test_render_value(self):
        source = {
            "str": "tests",
            "bool": "yes",
            "list": "0 1 2",
            "callable": "tests.config.test_basics.passthrough",
        }
        destination = {
            "str": "tests",
            "bool": True,
            "list": ["0", "1", "2"],
            "callable": passthrough,
        }

        # valid gets
        for typename, value in destination.items():
            assert value == basics.convert_string(None, source[typename], typename)

        # reprs
        for typename, value in source.items():
            assert ("str", value) == basics.convert_string(None, value, "repr")
        # invalid gets
        # not callable
        with pytest.raises(errors.ConfigurationError):
            basics.convert_string(None, source["str"], "callable")
        # not importable
        with pytest.raises(errors.ConfigurationError):
            basics.convert_string(None, source["bool"], "callable")
        # Bogus type.
        with pytest.raises(errors.ConfigurationError):
            basics.convert_string(None, source["bool"], "frob")

    def test_section_ref(self):
        @register(typename="spoon")
        def spoon():
            """Noop."""

        target_config = central.CollapsedConfig(
            configurables.get_definition(spoon), {}, None
        )

        class TestCentral:
            def collapse_named_section(self, section):
                try:
                    return {"target": target_config}[section]
                except KeyError:
                    raise errors.ConfigurationError(section)

        assert (
            basics.convert_string(TestCentral(), "target", "ref:spoon").collapse()
            == target_config
        )
        with pytest.raises(errors.ConfigurationError):
            basics.convert_string(TestCentral(), "missing", "ref:spoon").instantiate()

    def test_section_refs(self):
        @register(typename="spoon")
        def spoon():
            """Noop."""

        config1 = central.CollapsedConfig(configurables.get_definition(spoon), {}, None)
        config2 = central.CollapsedConfig(configurables.get_definition(spoon), {}, None)

        class TestCentral:
            def collapse_named_section(self, section):
                try:
                    return {"1": config1, "2": config2}[section]
                except KeyError:
                    raise errors.ConfigurationError(section)

        assert [config1, config2] == [
            ref.collapse()
            for ref in basics.convert_string(TestCentral(), "1 2", "refs:spoon")
        ]
        lazy_refs = basics.convert_string(TestCentral(), "2 3", "refs:spoon")
        assert len(lazy_refs) == 2
        with pytest.raises(errors.ConfigurationError):
            lazy_refs[1].collapse()


class TestConvertAsIs:
    source = {
        "str": "tests",
        "bool": True,
        "list": ["0", "1", "2"],
        "callable": passthrough,
    }

    def test_render_value(self):
        # try all combinations
        for arg, value in self.source.items():
            for typename in self.source:
                if arg == typename:
                    assert value == basics.convert_asis(None, value, typename)
                else:
                    with pytest.raises(errors.ConfigurationError):
                        basics.convert_asis(None, value, typename)

    def test_int(self):
        assert basics.convert_asis(None, 42, "int") == 42
        assert basics.convert_asis(None, 42, "repr") == ("int", 42)
        with pytest.raises(errors.ConfigurationError):
            basics.convert_asis(None, "42", "int")

    def test_repr(self):
        for typename, value in self.source.items():
            assert (typename, value) == basics.convert_asis(None, value, "repr")
        with pytest.raises(errors.ConfigurationError):
            basics.convert_asis(None, object(), "repr")

    def test_section_ref(self):
        ref = basics.HardCodedConfigSection({})
        with pytest.raises(errors.ConfigurationError):
            basics.convert_asis(None, 42, "ref:spoon")
        assert ref is basics.convert_asis(None, ref, "ref:spoon").section
        assert ("ref", ref) == basics.convert_asis(None, ref, "repr")

    def test_section_refs(self):
        ref = basics.HardCodedConfigSection({})
        with pytest.raises(errors.ConfigurationError):
            basics.convert_asis(None, [1, 2], "refs:spoon")
        assert ref is basics.convert_asis(None, [ref], "refs:spoon")[0].section
        assert ("refs", [ref]) == basics.convert_asis(None, [ref], "repr")


class TestParsers:
    def test_str_to_bool(self):
        # abuse assert is to make sure we get actual booleans, not some
        # weird object that happens to be True or False when converted
        # to a bool
        for string, output in [
            ("True", True),
            ("yes", True),
            ("1", True),
            ("False", False),
            ("no", False),
            ("0", False),
        ]:
            assert basics.str_to_bool(string) is output

    def test_str_to_int(self):
        for string, output in [("\t 1", 1), ("1", 1), ("-100", -100)]:
            assert basics.str_to_int(string) == output
        with pytest.raises(errors.ConfigurationError):
            basics.str_to_int("f")

    def test_str_to_str(self):
        for string, output in [
            ("\t ", ""),
            (" foo ", "foo"),
            (' " foo " ', " foo "),
            ('\t"', '"'),
            ("\nfoo\t\n bar\t", "foo   bar"),
            ('"a"', "a"),
            ("'a'", "a"),
            ("'a", "'a"),
            ('"a', '"a'),
        ]:
            assert basics.str_to_str(string) == output

    def test_str_to_list(self):
        for string, output in [
            ("foo", ["foo"]),
            ("\"f'oo\"  'b\"ar'", ["f'oo", 'b"ar']),
            ("", []),
            (" ", []),
            ('\\"hi ', ['"hi']),
            ("'\"hi'", ['"hi']),
            ('"\\"hi"', ['"hi']),
        ]:
            assert basics.str_to_list(string) == output
        for string in ['"', "'foo", 'ba"r', 'baz"']:
            with pytest.raises(errors.QuoteInterpretationError):
                basics.str_to_list(string)
        # make sure this explodes instead of returning something
        # confusing so we explode much later
        with pytest.raises(TypeError):
            basics.str_to_list(["no", "string"])


def test_parse_config_file(tmp_path):
    (fp := tmp_path / "file").write_text("foon")
    with pytest.raises(errors.ConfigurationError):
        basics.parse_config_file("/spork", None)

    def parser(f):
        return f.read()

    assert "foon" == basics.parse_config_file(fp, parser)

    assert_config_type(
        basics.parse_config_file,
        typename="configsection",
        types={"parser": "callable", "path": "str"},
        positional=["path", "parser"],
        required=["path", "parser"],
    )
