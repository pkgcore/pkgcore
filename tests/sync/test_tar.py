import os
import urllib.error
from unittest import mock

import pytest

from pkgcore.sync import base
from pkgcore.sync.tar import tar_syncer
from pkgcore.test.config import assert_config_type


class TestTarSyncer:
    def test_uri_parse(self):
        assert tar_syncer.parse_uri("tar+http://repo.tar.gz") == "http://repo.tar.gz"

        # missing actual URI protocol
        with pytest.raises(base.UriError):
            tar_syncer.parse_uri("tar+://repo.tar.gz")

        # invalid compression suffix
        with pytest.raises(base.UriError):
            tar_syncer.parse_uri("tar+https://repo.tar.foo")

        for ext in tar_syncer.supported_exts:
            for proto in ("http", "https"):
                for uri in (f"tar+{proto}://repo{ext}", f"{proto}://repo{ext}"):
                    o = tar_syncer("/tmp/foon", uri)
                    assert o.uri == f"{proto}://repo{ext}"

    @mock.patch("urllib.request.urlopen")
    def test_connection_error(self, urlopen, tmp_path):
        urlopen.side_effect = urllib.error.URLError("Name or service not known")
        syncer = tar_syncer(str(tmp_path / "repo"), "https://example.org/repo.tar.gz")
        with pytest.raises(base.SyncError, match="Name or service not known"):
            syncer.sync()

    @mock.patch("urllib.request.urlopen")
    def test_not_modified(self, urlopen, tmp_path):
        urlopen.side_effect = urllib.error.HTTPError(
            "https://example.org/repo.tar.gz", 304, "Not Modified", {}, None
        )
        syncer = tar_syncer(str(tmp_path / "repo"), "https://example.org/repo.tar.gz")
        assert syncer.sync()

    def test_config_api(self):
        assert_config_type(
            tar_syncer,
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


@pytest.mark_network
class TestTarSyncerReal:
    def test_sync(self, tmp_path):
        path = tmp_path / "repo"
        syncer = tar_syncer(
            str(path), "https://github.com/pkgcore/pkgrepo/archive/master.tar.gz"
        )
        assert syncer.sync()
        layout_conf = os.path.join(path, "metadata", "layout.conf")
        assert os.path.exists(layout_conf)
        stat = os.stat(layout_conf)
        # re-sync and verify that the repo didn't get replaced
        assert syncer.sync()
        assert stat == os.stat(layout_conf)
        # forcibly re-sync and verify that the repo gets replaced
        assert syncer.sync(force=True)
        assert stat != os.stat(layout_conf)
