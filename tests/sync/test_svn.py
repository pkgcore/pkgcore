from unittest import mock

import pytest

from pkgcore.sync import base, svn
from pkgcore.test.config import assert_config_type


class TestSVNSyncer:
    @pytest.fixture(autouse=True)
    def _setup(self, tmp_path):
        self.repo_path = tmp_path / "repo"

    def test_uri_parse(self):
        with pytest.raises(base.UriError):
            svn.svn_syncer.parse_uri("svn+://dar")

        # external binary doesn't exist
        with mock.patch("shutil.which") as which:
            which.return_value = None
            with pytest.raises(base.SyncError):
                svn.svn_syncer(str(self.repo_path), "svn+http://foon.com/dar")

        # fake that the external binary exists
        with mock.patch("shutil.which") as which:
            which.return_value = "svn"
            o = svn.svn_syncer(str(self.repo_path), "svn+http://dar")
            assert o.uri == "http://dar"

    def test_config_api(self):
        assert_config_type(
            svn.svn_syncer,
            typename="syncer",
            types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
        )
