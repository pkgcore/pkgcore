import os
import pwd
from unittest import mock

import pytest

from pkgcore import os_data
from pkgcore.sync import base, git, tar
from pkgcore.test.config import assert_config_type

existing_user = pwd.getpwall()[0].pw_name
existing_uid = pwd.getpwnam(existing_user).pw_uid


class TestSyncer:
    @pytest.fixture(autouse=True)
    def _setup(self, tmp_path):
        self.repo_path = str(tmp_path / "repo")

    def test_split_users(self):
        o = base.Syncer(self.repo_path, "http://dar")
        assert o.uid == os.getuid()
        assert o.uri == "http://dar"

        o = base.Syncer(self.repo_path, f"http://{existing_user}::@site")
        assert o.uid == existing_uid
        assert o.uri == "http://site"

        o = base.Syncer(self.repo_path, f"http://{existing_user}::foon@site")
        assert o.uid == existing_uid
        assert o.uri == "http://foon@site"

        o = base.Syncer(self.repo_path, f"{existing_user}::foon@site")
        assert o.uid == existing_uid
        assert o.uri == "foon@site"

        with pytest.raises(base.MissingLocalUser):
            base.Syncer(self.repo_path, "foo_nonexistent_user::foon@site")

    @mock.patch("pkgcore.sync.base.subprocess.run")
    def test_usersync_disabled(self, run):
        o = base.Syncer(self.repo_path, "http://foo/bar.git", usersync=False)
        assert o.uid == os_data.uid
        assert o.gid == os_data.gid

    @mock.patch("pkgcore.sync.base.subprocess.run")
    def test_usersync_portage_perms(self, run):
        # sync uses portage perms if repo dir doesn't exist
        o = base.Syncer(self.repo_path, "http://foo/bar.git", usersync=True)
        assert o.uid == os_data.portage_uid
        assert o.gid == os_data.portage_gid

    @mock.patch("pkgcore.sync.base.subprocess.run")
    def test_usersync_repo_dir_perms(self, run):
        # and repo dir perms if it does exist
        with mock.patch("os.stat") as stat:
            stat.return_value = mock.Mock(st_uid=1234, st_gid=5678)
            o = base.Syncer(self.repo_path, "http://foo/bar.git", usersync=True)
            stat.assert_called()
            assert o.uid == 1234
            assert o.gid == 5678

    def test_config_api(self):
        assert_config_type(
            base.Syncer,
            typename="syncer",
            types={
                "default_verbosity": "int",
                "opts": "str",
                "path": "str",
                "uri": "str",
                "usersync": "bool",
            },
            positional=["path", "uri"],
            required=["path", "uri"],
        )


def test_require_binary_skips_cwd(tmp_path, monkeypatch):
    (binary := tmp_path / "foo").write_text("#!/bin/sh\n")
    binary.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", "")
    assert base.ExternalSyncer.require_binary("foo", fatal=False) is None


@mock.patch("shutil.which")
class TestExternalSyncer:
    @pytest.fixture(autouse=True)
    def _setup(self, tmp_path):
        self.repo_path = str(tmp_path / "repo")

    def test_missing_binary(self, which):
        which.return_value = None
        with pytest.raises(base.MissingBinary):
            base.ExternalSyncer(self.repo_path, "http://dar")

    def test_existing_binary(self, which):
        # fake external syncer
        class FooSyncer(base.ExternalSyncer):
            binary = "foo"

        # fake that the external binary exists
        which.side_effect = lambda x: x

        o = FooSyncer(self.repo_path, "http://dar")
        assert o.uri == "http://dar"
        assert o.binary == "foo"

    @mock.patch("pkgcore.sync.base.subprocess.run")
    def test_usersync(self, run, which):
        # fake external syncer
        class FooSyncer(base.ExternalSyncer):
            binary = "foo"

        # fake that the external binary exists
        which.side_effect = lambda x: x

        o = FooSyncer(self.repo_path, "http://dar")
        o.uid = 1234
        o.gid = 2345
        o._spawn("cmd")
        assert run.call_args[1]["user"] == o.uid
        assert run.call_args[1]["group"] == o.gid

    def test_config_api(self, which):
        assert_config_type(
            base.ExternalSyncer,
            typename="syncer",
            types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
        )


@mock.patch("shutil.which", return_value="git")
@mock.patch("pkgcore.sync.base.subprocess.run")
class TestVcsSyncer:
    def test_hyphen_uri(self, run, which, tmp_path):
        with pytest.raises(base.UriError) as excinfo:
            git.git_syncer(str(tmp_path), "git+--upload-pack=whatever")
        assert "must not start with a hyphen" in str(excinfo.value)

    def test_basedir_perms_error(self, run, which, tmp_path):
        syncer = git.git_syncer(str(tmp_path), "git://blah.git")
        with pytest.raises(base.PathError), mock.patch("os.stat") as stat:
            stat.side_effect = OSError("fake exception")
            syncer.sync()

    def test_basedir_is_file_error(self, run, which, tmp_path):
        repo = tmp_path / "repo"
        repo.touch()
        syncer = git.git_syncer(str(repo), "git://blah.git")

        # basedir gets '/' appended by default and stat errors out
        with pytest.raises(base.PathError) as excinfo:
            syncer.sync()

        # remove trailing slash from basedir and file check catches it instead
        syncer.basedir = str(repo)
        with pytest.raises(base.PathError) as excinfo:
            syncer.sync()
        assert "isn't a directory" in str(excinfo.value)

    def test_verbose_sync(self, run, which, tmp_path):
        syncer = git.git_syncer(str(tmp_path), "git://blah.git")
        syncer.sync(verbosity=1)
        assert "-v" == run.call_args[0][0][-1]
        syncer.sync(verbosity=2)
        assert "-vv" == run.call_args[0][0][-1]

    def test_quiet_sync(self, run, which, tmp_path):
        syncer = git.git_syncer(str(tmp_path), "git://blah.git")
        syncer.sync(verbosity=-1)
        assert "-q" == run.call_args[0][0][-1]

    def test_config_api(self, run, which):
        assert_config_type(
            base.VcsSyncer,
            typename="syncer",
            types={"opts": "str", "path": "str", "uri": "str", "usersync": "bool"},
        )


class TestGenericSyncer:
    def test_init(self):
        with pytest.raises(base.UriError):
            base.GenericSyncer("/", "seriouslynotaprotocol://blah/")

        syncer = base.GenericSyncer("/", "tar+https://blah.tar.gz")
        assert tar.tar_syncer is syncer.__class__

    def test_config_api(self):
        assert_config_type(
            base.GenericSyncer,
            typename="syncer",
            types={"basedir": "str", "opts": "str", "uri": "str", "usersync": "bool"},
            positional=["basedir", "uri"],
            required=["basedir", "uri"],
        )
