import os
from unittest import mock

import pytest

from pkgcore.sync import base, git
from pkgcore.test.config import assert_config_type


class TestGitSyncer:
    @pytest.fixture(autouse=True)
    def _setup(self, tmp_path):
        self.repo_path = tmp_path / "repo"

    def test_uri_parse(self):
        assert git.git_syncer.parse_uri("git+http://dar") == "http://dar"

        with pytest.raises(base.UriError):
            git.git_syncer.parse_uri("git+://dar")

        # external binary doesn't exist
        with mock.patch("shutil.which") as which:
            which.return_value = None
            with pytest.raises(base.SyncError):
                git.git_syncer(str(self.repo_path), "git+http://foon.com/dar")

        # fake that the external binary exists
        with mock.patch("shutil.which") as which:
            which.return_value = "git"
            for proto in ("http", "https"):
                for uri in (f"git+{proto}://repo.git", f"{proto}://repo.git"):
                    o = git.git_syncer(str(self.repo_path), uri)
                    assert o.uri == f"{proto}://repo.git"

    @mock.patch("pkgcore.sync.base.subprocess.run")
    def test_sync(self, run):
        uri = "git://foo.git"
        with mock.patch("shutil.which", return_value="git"):
            syncer = git.git_syncer(str(self.repo_path), uri)
        # initial sync
        syncer.sync()
        assert run.call_args[0] == (
            ["git", "clone", uri, str(self.repo_path) + os.path.sep],
        )
        assert run.call_args[1]["cwd"] is None
        # repo update
        self.repo_path.mkdir()
        syncer.sync()
        assert run.call_args[0] == (["git", "pull"],)
        assert run.call_args[1]["cwd"] == syncer.basedir

    def test_config_api(self):
        assert_config_type(
            git.git_syncer,
            typename="syncer",
            types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
        )


@pytest.mark_network
class TestGitSyncerReal:
    def test_sync(self, tmp_path):
        path = tmp_path / "repo"
        syncer = git.git_syncer(str(path), "https://github.com/pkgcore/pkgrepo.git")
        assert syncer.sync()
        assert os.path.exists(os.path.join(path, "metadata", "layout.conf"))
        assert syncer.sync()
