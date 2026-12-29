from pkgcore.test.config import assert_config_type
from pkgcore.vdb.ondisk import ConfiguredTree, tree


class Test_tree:
    def test_config_api(self):
        assert_config_type(
            tree,
            typename="repo",
            types={
                "cache_location": "str",
                "disable_cache": "bool",
                "location": "str",
                "repo_id": "str",
            },
            required=["location"],
        )


class TestConfiguredTree:
    def test_config_api(self):
        assert_config_type(
            ConfiguredTree,
            typename="repo",
            types={
                "cache_location": "str",
                "disable_cache": "bool",
                "domain": "str",
                "domain_settings": "str",
                "location": "str",
                "repo_id": "str",
                "vdb": "str",
            },
            required=["vdb", "domain", "domain_settings"],
        )
