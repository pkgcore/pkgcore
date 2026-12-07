from unittest import mock

import pytest

from pkgcore.sync import base, darcs
from pkgcore.test.config import assert_config_type


class TestDarcsSyncer:
    @pytest.fixture(autouse=True)
    def _setup(self, tmp_path):
        self.repo_path = tmp_path / "repo"

    def test_uri_parse(self):
        assert darcs.darcs_syncer.parse_uri("darcs+http://dar") == "http://dar"

        with pytest.raises(base.UriError):
            darcs.darcs_syncer.parse_uri("darcs://dar")

        # external binary doesn't exist
        with mock.patch("shutil.which") as which:
            which.return_value = None
            with pytest.raises(base.SyncError):
                darcs.darcs_syncer(str(self.repo_path), "darcs+http://foon.com/dar")

        # fake that the external binary exists
        with mock.patch("shutil.which") as which:
            which.return_value = "bzr"
            o = darcs.darcs_syncer(str(self.repo_path), "darcs+http://dar")
            assert o.uri == "http://dar"

    def test_config_api(self):
        assert_config_type(
            darcs.darcs_syncer,
            typename="syncer",
            types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
        )
