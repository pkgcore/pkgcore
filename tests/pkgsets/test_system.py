from pkgcore.pkgsets.system import SystemSet
from pkgcore.test.config import assert_config_def


class TestSystemSet:
    def test_config_api(self):
        assert_config_def(
            SystemSet,
            typename="pkgset",
            args={"profile": "ref:profile"},
            required=["profile"],
        )
