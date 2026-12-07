from pkgcore.pkgsets.system import SystemSet
from pkgcore.test.config import assert_config_type


class TestSystemSet:
    def test_config_api(self):
        assert_config_type(
            SystemSet,
            typename="pkgset",
            types={"profile": "ref:profile"},
            positional=["profile"],
            required=["profile"],
        )
