import os
from unittest import mock

import pytest

from pkgcore.sync import base, hg
from pkgcore.test.config import assert_config_type


class TestHgSyncer:
    @pytest.fixture(autouse=True)
    def _setup(self, tmp_path):
        self.repo_path = tmp_path / "repo"

    def test_uri_parse(self):
        assert hg.hg_syncer.parse_uri("hg+http://dar") == "http://dar"
        assert hg.hg_syncer.parse_uri("mercurial+http://dar") == "http://dar"

        with pytest.raises(base.UriError):
            hg.hg_syncer.parse_uri("hg://dar")

        # external binary doesn't exist
        with mock.patch("shutil.which") as which:
            which.return_value = None
            with pytest.raises(base.SyncError):
                hg.hg_syncer(str(self.repo_path), "hg+http://foon.com/dar")

        # fake that the external binary exists
        with mock.patch("shutil.which") as which:
            which.return_value = "hg"
            o = hg.hg_syncer(str(self.repo_path), "hg+http://dar")
            assert o.uri == "http://dar"

    @mock.patch("pkgcore.sync.base.subprocess.run")
    def test_sync(self, run):
        uri = "https://foo/bar"
        with mock.patch("shutil.which", return_value="hg"):
            syncer = hg.hg_syncer(str(self.repo_path), f"hg+{uri}")

        # initial sync
        syncer.sync()
        assert run.call_args[0] == (
            ["hg", "clone", uri, str(self.repo_path) + os.path.sep],
        )
        assert run.call_args[1]["cwd"] is None
        # repo update
        self.repo_path.mkdir()
        syncer.sync()
        assert run.call_args[0] == (["hg", "pull", "-u", uri],)
        assert run.call_args[1]["cwd"] == syncer.basedir

    def test_config_api(self):
        assert_config_type(
            hg.hg_syncer,
            typename="syncer",
            types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
        )
