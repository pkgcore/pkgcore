import io

from pkgcore.config import basics
from pkgcore.config.hint import configurable
from pkgcore.ebuild import atom, cpv
from pkgcore.fs import fs
from pkgcore.fs.contents import contentsSet
from pkgcore.repository import util
from pkgcore.scripts import pquery
from pkgcore.test.misc import FakePkg
from pkgcore.test.scripts.helpers import ArgParseMixin


@configurable(
    typename="domain",
    types={"repos": "refs:repo", "root": "str", "vdb": "refs:repo"},
    positional=["repos", "vdb"],
    required=["repos", "vdb"],
)
class FakeDomain:
    def __init__(self, repos, vdb, root="/"):
        object.__init__(self)
        self.source_repos = repos
        self.installed_repos = vdb
        self.root = root


@configurable(typename="repo")
def fake_repo():
    return util.SimpleTree(
        {"spork": {"foon": ("1", "2")}}, pkg_klass=FakePkg.for_tree_usage
    )


@configurable(typename="repo")
def fake_vdb():
    return util.SimpleTree({})


domain_config = basics.HardCodedConfigSection(
    {
        "class": FakeDomain,
        "repos": [basics.HardCodedConfigSection({"class": fake_repo})],
        "vdb": [basics.HardCodedConfigSection({"class": fake_vdb})],
        "default": True,
    }
)


class TestCommandline(ArgParseMixin):
    _argparser = pquery.argparser

    def test_parser(self):
        self.assertError(
            "argument --min: not allowed with argument --max", "--max", "--min"
        )
        self.parse("--all", domain=domain_config)

    def test_no_domain(self):
        self.assertError(
            "config error: no default object of type 'domain' found.  "
            "Please either fix your configuration, or set the domain via the --domain option.",
            "--all",
        )

    def test_missing_metadata(self):
        simple_repo_config = basics.HardCodedConfigSection(
            {
                "class": FakeDomain,
                "repos": [
                    basics.HardCodedConfigSection(
                        # note we're using a raw CPV; this is to remove all metadata attributes and force pquery
                        # to display its behaviour for missing.
                        {
                            "class": configurable(typename="repo")(
                                lambda: util.SimpleTree(
                                    {"abc": {"def": ["2"]}}, pkg_klass=cpv.VersionedCPV
                                )
                            )
                        }
                    )
                ],
                "vdb": [basics.HardCodedConfigSection({"class": fake_vdb})],
                "default": True,
            }
        )
        self.assertOut(
            [
                " * abc/def-2",
                "     repo: MISSING",
                "     description: MISSING",
                "     homepage: MISSING",
                "     license: MISSING",
                "",
            ],
            "-v",
            "--max",
            "--all",
            test_domain=simple_repo_config,
        )
        self.assertOut(
            ["abc/def-2 (MISSING)"],
            "--format",
            "{category}/{package}-{version} ({repo})",
            test_domain=simple_repo_config,
        )

    def test_atom(self):
        config = self.parse("--print-revdep", "a/spork", "--all", domain=domain_config)
        assert config.print_revdep == [atom.atom("a/spork")]

    def test_no_contents(self):
        self.assertOut([], "--contents", "--all", test_domain=domain_config)

    def test_first_across_repos(self):
        two_repos = basics.HardCodedConfigSection(
            {
                "class": FakeDomain,
                "repos": [
                    basics.HardCodedConfigSection({"class": fake_repo}),
                    basics.HardCodedConfigSection({"class": fake_repo}),
                ],
                "vdb": [basics.HardCodedConfigSection({"class": fake_vdb})],
                "default": True,
            }
        )
        self.assertOut(["spork/foon-1"], "-1", "spork/foon", test_domain=two_repos)

    def test_stdin_skips_blank_lines(self, monkeypatch):
        monkeypatch.setattr(pquery.sys, "stdin", io.StringIO("spork/foon\n\n  \n"))
        self.assertOut(["spork/foon-2"], "--max", "-", test_domain=domain_config)

    def test_owns_through_symlinked_dir(self, tmp_path):
        (tmp_path / "usr" / "bin").mkdir(parents=True)
        (tmp_path / "bin").symlink_to("usr/bin")

        class Pkg(cpv.VersionedCPV):
            contents = contentsSet([fs.fsFile("/usr/bin/ls", strict=False)])

        vdb = configurable(typename="repo")(
            lambda: util.SimpleTree({"sys-apps": {"coreutils": ("1",)}}, pkg_klass=Pkg)
        )
        config = basics.HardCodedConfigSection(
            {
                "class": FakeDomain,
                "repos": [],
                "vdb": [basics.HardCodedConfigSection({"class": vdb})],
                "root": str(tmp_path),
                "default": True,
            }
        )
        for path in ("/usr/bin/ls", "/bin/ls", "/usr/bin/../bin/ls"):
            self.assertOut(["sys-apps/coreutils-1"], "--owns", path, test_domain=config)
        self.assertOut([], "--owns", "/sbin/ls", test_domain=config)


def test_revdep_pkgs_match_ignores_use_deps():
    pkg = FakePkg("dev-python/snakeoil-0.11.0", iuse=["foo"], use=[])
    assert pquery._revdep_pkgs_match(
        (pkg,), atom.atom(">=dev-python/snakeoil-0.11.0[foo]")
    )
    # a non-matching version is still rejected
    assert not pquery._revdep_pkgs_match(
        (pkg,), atom.atom(">=dev-python/snakeoil-99[foo]")
    )
