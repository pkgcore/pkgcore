import gzip
import os

import pytest
from snakeoil.chksum import LazilyHashedPath

from pkgcore.cache import errors, flat_hash
from pkgcore.ebuild import repo_objs, repository
from pkgcore.test.config import assert_config_type

from . import test_base


class db(flat_hash.database):
    def __setitem__(self, cpv, data):
        data["_chf_"] = test_base._chf_obj
        return flat_hash.database.__setitem__(self, cpv, data)

    def __getitem__(self, cpv):
        d = dict(flat_hash.database.__getitem__(self, cpv).items())
        d.pop(f"_{self.chf_type}_", None)
        return d


generic_data = (
    "sys-libs/libtrash-2.4",
    (
        ("DEPEND", "virtual/libc dev-lang/perl"),
        ("DESCRIPTION", "provides a trash can by intercepting calls..."),
        ("EAPI", ""),
        ("HOMEPAGE", "http://pages.stern.nyu.edu/~marriaga/software/libtrash/"),
        ("IUSE", ""),
        ("KEYWORDS", "~amd64 ~ppc ~x86"),
        ("LICENSE", "GPL-2"),
        ("PDEPEND", ""),
        ("RDEPEND", "virtual/libc dev-lang/perl"),
        ("RESTRICT", ""),
        ("SLOT", "0"),
        ("SRC_URI", "http://pages.stern.nyu.edu/~marriaga/software/blah.tgz"),
        (
            "_eclasses_",
            {
                "toolchain-funcs": LazilyHashedPath(
                    "/var/gentoo/repos/gentoo/eclass", mtime=1155996352
                ),
                "multilib": LazilyHashedPath(
                    "/var/gentoo/repos/gentoo/eclass", mtime=1156014349
                ),
                "eutils": LazilyHashedPath(
                    "/var/gentoo/repos/gentoo/eclass", mtime=1155996352
                ),
                "portability": LazilyHashedPath(
                    "/var/gentoo/repos/gentoo/eclass", mtime=1141850196
                ),
            },
        ),
        ("_mtime_", 1000),
    ),
)


class TestFlatHash:
    @pytest.fixture
    def db(self, tmp_path, request):
        return db(str(tmp_path), auxdbkeys=self.cache_keys, readonly=request.param)

    cache_keys = (
        "DEPENDS",
        "RDEPEND",
        "EAPI",
        "HOMEPAGE",
        "KEYWORDS",
        "LICENSE",
        "PDEPEND",
        "RESTRICT",
        "SLOT",
        "SRC_URI",
        "_eclasses_",
        "_mtime_",
    )

    # truncating the original metadata we grabbed for 80 char...
    test_data = (generic_data,)

    @pytest.mark.parametrize("db", (False,), indirect=True)
    def test_readwrite(self, db):
        for key, raw_data in self.test_data:
            d = dict(raw_data)
            db[key] = d
        db.commit()

    @pytest.mark.parametrize("db", (True,), indirect=True)
    def test_readonly(self, db):
        for key, raw_data in self.test_data:
            d = dict(raw_data)
            with pytest.raises(errors.ReadOnly):
                db[key] = d

    @pytest.mark.parametrize("db", (False,), indirect=True)
    def test_setitem(self, db):
        for key, raw_data in self.test_data:
            d = dict(raw_data)
            db[key] = d

    def test_config_api(self):
        assert_config_type(
            flat_hash.database,
            typename="cache",
            types={
                "auxdbkeys": "list",
                "label": "str",
                "location": "str",
                "readonly": "bool",
            },
            positional=["location"],
            required=["location"],
        )


class TestMd5Cache:
    def test_config_api(self):
        assert_config_type(
            flat_hash.md5_cache,
            typename="cache",
            types={
                "auxdbkeys": "list",
                "label": "str",
                "location": "str",
                "readonly": "bool",
            },
            positional=["location"],
            required=["location"],
        )


def test_regen_keeps_rsync_manifests(repo):
    repo.create_ebuild("cat/pkg-1")
    cache_dir = os.path.join(repo.location, "metadata", "md5-cache")
    manifests = [
        os.path.join(cache_dir, "Manifest.gz"),
        os.path.join(cache_dir, "cat", "Manifest.gz"),
    ]
    os.makedirs(os.path.dirname(manifests[1]))
    for path in manifests:
        with gzip.open(path, "wt") as f:
            f.write("DATA pkg-1 1 BLAKE2B 00\n")
    tree = repository.UnconfiguredTree(
        repo.location,
        repo_config=repo_objs.RepoConfig(location=repo.location),
        cache=(flat_hash.md5_cache(repo.location),),
    )
    assert tree.operations.regen_cache() == 0
    assert all(os.path.exists(path) for path in manifests)
    assert sorted(tree.cache[0]) == ["cat/pkg-1"]


def test_regen_removes_interrupted_writes(repo):
    repo.create_ebuild("cat/pkg-1")
    cache_dir = os.path.join(repo.location, "metadata", "md5-cache")
    leftover = os.path.join(cache_dir, "cat", ".update.4242.pkg-1")
    os.makedirs(os.path.dirname(leftover))
    with open(leftover, "w") as f:
        f.write("EAPI=8\n")
    tree = repository.UnconfiguredTree(
        repo.location,
        repo_config=repo_objs.RepoConfig(location=repo.location),
        cache=(flat_hash.md5_cache(repo.location),),
    )
    assert tree.operations.regen_cache() == 0
    assert os.listdir(os.path.dirname(leftover)) == ["pkg-1"]


def test_regen_experimental_use_keys(repo):
    for name, flag in (("foo", "a"), ("bar", "b")):
        with open(os.path.join(repo.location, "eclass", f"{name}.eclass"), "w") as f:
            f.write(f'IUSE_RUNTIME="{flag}"\nMASKED_USE="!{flag}? ( x )"\n')
    repo.create_ebuild(
        "cat/pkg-1",
        eapi="9",
        data='IUSE_RUNTIME="c"\nMASKED_USE="!c? (\n\tx )"\ninherit foo bar\n',
    )
    repo.create_ebuild("cat/pkg-2", eapi="9")
    cache = flat_hash.md5_cache(repo.location)
    tree = repository.UnconfiguredTree(
        repo.location,
        repo_config=repo_objs.RepoConfig(location=repo.location),
        cache=(cache,),
    )
    assert tree.operations.regen_cache() == 0
    entry = cache["cat/pkg-1"]
    assert entry["IUSE_RUNTIME"] == "c a b"
    assert entry["MASKED_USE"] == "!c? ( x ) !a? ( x ) !b? ( x )"
    assert not {"IUSE_RUNTIME", "MASKED_USE"} & cache["cat/pkg-2"].keys()


def test_failed_write_removes_temp_file(tmp_path):
    class Unwritable:
        def __str__(self):
            raise OSError(28, "No space left on device")

    cache = flat_hash.database(str(tmp_path), auxdbkeys=["DESCRIPTION"])
    with pytest.raises(errors.CacheCorruption):
        cache._setitem("cat/pkg-1", {"DESCRIPTION": Unwritable()})
    assert os.listdir(tmp_path / "cat") == []
