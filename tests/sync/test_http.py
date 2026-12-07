from pkgcore.sync.http import http_syncer
from pkgcore.test.config import assert_config_type


class Test_http_syncer:
    def test_config_api(self):
        assert_config_type(
            http_syncer,
            typename="syncer",
            types={
                "basedir": "str",
                "opts": "str",
                "path": "str",
                "uri": "str",
                "usersync": "bool",
            },
            positional=["basedir", "uri"],
            required=["basedir", "uri"],
        )
