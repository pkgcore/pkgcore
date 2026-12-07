from pkgcore.pkgsets.live_rebuild_set import EclassConsumerSet
from pkgcore.test.config import assert_config_type


class TestEclassConsumerSet:
    def test_config_api(self):
        assert_config_type(
            EclassConsumerSet,
            typename="pkgset",
            types={"eclasses": "list", "repos": "refs:repo", "vdb": "refs:repo"},
            positional=["vdb", "repos", "eclasses"],
            required=["vdb", "repos", "eclasses"],
        )
