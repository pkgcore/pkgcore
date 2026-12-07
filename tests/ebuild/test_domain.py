from unittest import mock

import pytest

from pkgcore.ebuild import domain as domain_mod
from pkgcore.ebuild import profiles
from pkgcore.ebuild.atom import atom
from pkgcore.fs.livefs import iter_scan
from pkgcore.restrictions import packages
from pkgcore.test.config import assert_config_type
from pkgcore.test.misc import FakePkg

from .test_profiles import profile_mixin


class TestDomain:
    @pytest.fixture(autouse=True, scope="function")
    def _setup(self, tmp_path_factory):
        self.confdir = tmp_path_factory.mktemp("conf")
        self.rootdir = tmp_path_factory.mktemp("root")
        self.pmixin = profile_mixin()
        self.profile_base = tmp_path_factory.mktemp("profiles")
        self.profile1 = self.profile_base / "profile1"
        self.pmixin.mk_profile(self.profile_base, str(self.profile1))
        self.pusedir = self.confdir / "package.use"
        self.pusedir.mkdir()
        self.pkeywordsdir = self.confdir / "package.accept_keywords"
        self.pkeywordsdir.mkdir()

    def mk_domain(self, **settings):
        return domain_mod.domain(
            profiles.OnDiskProfile(str(self.profile_base), "profile1"),
            [],
            [],
            root=str(self.rootdir),
            config_dir=self.confdir,
            **settings,
        )

    def test_sorting(self):
        """assert that configuration files are read in alphanum ordering"""
        # assert the base state; no files, no content.
        assert () == self.mk_domain().pkg_use

        (self.pusedir / "00").write_text("*/* X")
        (self.pusedir / "01").write_text("*/* -X Y")

        # Force the returned ordering to be reversed; this is to assert that
        # the domain forces a sort.
        orig_func = iter_scan

        def rev_iter_scan(*args, **kwargs):
            return iter(sorted(orig_func(*args, **kwargs), reverse=True))

        with (
            mock.patch("pkgcore.fs.livefs.iter_scan", side_effect=rev_iter_scan),
            mock.patch("pkgcore.ebuild.domain.iter_scan", side_effect=rev_iter_scan),
        ):
            assert (
                (packages.AlwaysTrue, ((), ("X",))),
                (packages.AlwaysTrue, (("X",), ("Y",))),
            ) == self.mk_domain().pkg_use

    def test_use_expand_syntax(self):
        (self.pusedir / "a").write_text(
            """
            */* x_y1
            # unrelated is there to verify that it's unaffected by the USE_EXPAND
            */* unrelated X: -y1 y2
            # multiple USE_EXPANDs
            */* unrelated X: -y1 y2 Z: -z3 z4
            # cleanup previous
            */* x y -* z
            # cleanup previous USE_EXPAND
            */* unrelated Y: y1 -* y2 Z: z1 -* -z2
            """
        )

        assert (
            (packages.AlwaysTrue, ((), ("x_y1",))),
            (
                packages.AlwaysTrue,
                (
                    ("x_y1",),
                    (
                        "unrelated",
                        "x_y2",
                    ),
                ),
            ),
            (
                packages.AlwaysTrue,
                (
                    ("x_y1", "z_z3"),
                    (
                        "unrelated",
                        "x_y2",
                        "z_z4",
                    ),
                ),
            ),
            (
                packages.AlwaysTrue,
                (
                    ("*",),
                    ("z",),
                ),
            ),
            (
                packages.AlwaysTrue,
                (
                    (
                        "y_*",
                        "z_*",
                        "z_z2",
                    ),
                    (
                        "unrelated",
                        "y_y2",
                    ),
                ),
            ),
        ) == self.mk_domain().pkg_use

    def test_stable_use_defaults(self):
        """EAPI 9 use.stable/package.use.stable: default USE flags that only
        apply to packages merged via a stable keyword"""

        (self.profile1 / "make.defaults").write_text(
            'ARCH="amd64"\nACCEPT_KEYWORDS="amd64"\n'
        )
        (self.profile1 / "eapi").write_text("9")
        (self.profile1 / "use.stable").write_text("globalflag")
        (self.profile1 / "package.use").write_text("dev-util/foo baseflag")
        (self.profile1 / "package.use.stable").write_text("dev-util/foo stableflag")

        domain = self.mk_domain()
        iuse = ("globalflag", "baseflag", "stableflag")

        # package merged as stable -> use.stable + package.use.stable apply
        stable_pkg = FakePkg("dev-util/foo-1", iuse=iuse, keywords=["amd64"])
        _, enabled, _ = domain.get_package_use_unconfigured(stable_pkg)
        assert {"baseflag", "stableflag", "globalflag"} <= enabled

        # package merged as unstable -> only package.use applies
        unstable_pkg = FakePkg("dev-util/foo-1", iuse=iuse, keywords=["~amd64"])
        _, enabled, _ = domain.get_package_use_unconfigured(unstable_pkg)
        assert "baseflag" in enabled
        assert "stableflag" not in enabled
        assert "globalflag" not in enabled

    @pytest.mark.parametrize(
        ("accept", "accepted"),
        (
            ("**", {(), ("amd64",), ("~amd64",), ("~x86",)}),
            ("*", {("amd64",)}),
            ("~*", {("~amd64",), ("~x86",)}),
        ),
    )
    def test_accept_keywords_wildcards(self, accept, accepted):
        (self.profile1 / "make.defaults").write_text(
            f'ARCH="amd64"\nACCEPT_KEYWORDS="{accept}"\n'
        )
        filt = self.mk_domain()._make_keywords_filter((accept,), ())
        for keywords in ((), ("amd64",), ("~amd64",), ("~x86",)):
            pkg = FakePkg("dev-util/foo-1", keywords=keywords)
            assert filt.match(pkg) == (keywords in accepted), keywords

    def use_layers_domain(self, **settings):
        (self.profile1 / "make.defaults").write_text(
            'ARCH="amd64"\nACCEPT_KEYWORDS="amd64"\nUSE="profileflag"\n'
            'USE_EXPAND="VIDEO_CARDS"\nVIDEO_CARDS="fbdev"\n'
        )
        (self.profile1 / "package.use").write_text(
            "dev-util/foo foo -bar video_cards_intel\n"
        )
        return self.mk_domain(**settings)

    def enabled(self, domain, cpv="dev-util/foo-1"):
        iuse = ("foo", "bar", "profileflag", "video_cards_intel", "video_cards_amdgpu")
        pkg = FakePkg(cpv, iuse=iuse, keywords=["amd64"])
        _, enabled, _ = domain.get_package_use_unconfigured(pkg)
        return enabled.intersection(iuse)

    def test_profile_package_use(self):
        assert self.enabled(self.use_layers_domain()) == {
            "foo",
            "profileflag",
            "video_cards_intel",
        }

    def test_make_conf_overrides_profile_package_use(self):
        domain = self.use_layers_domain(USE="-foo bar")
        assert self.enabled(domain) == {"bar", "profileflag", "video_cards_intel"}

    def test_make_conf_use_expand_replaces_profile_package_use(self):
        domain = self.use_layers_domain(VIDEO_CARDS="amdgpu")
        assert self.enabled(domain) == {"foo", "profileflag", "video_cards_amdgpu"}

    def test_make_conf_clear_all(self):
        domain = self.use_layers_domain(USE="-* bar")
        assert self.enabled(domain) == {"bar"}
        assert self.enabled(domain, "dev-util/other-1") == {"bar"}

    def test_user_package_use_overrides_make_conf(self):
        (self.pusedir / "a").write_text("dev-util/foo foo")
        domain = self.use_layers_domain(USE="-foo")
        assert "foo" in self.enabled(domain)

    def test_env_overrides_user_package_use(self, monkeypatch):
        (self.pusedir / "a").write_text("dev-util/foo foo")
        monkeypatch.setenv("USE", "-foo")
        domain = self.use_layers_domain()
        assert "foo" not in self.enabled(domain)

    def test_env_d_incrementals(self):
        (self.rootdir / "etc").mkdir()
        (self.rootdir / "etc" / "profile.env").write_text(
            "export CONFIG_PROTECT='/usr/share/config'\n"
            "export CONFIG_PROTECT_MASK='/etc/sandbox.d'\n"
        )
        (self.profile1 / "make.defaults").write_text(
            'ARCH="amd64"\nACCEPT_KEYWORDS="amd64"\nCONFIG_PROTECT="/etc"\n'
        )
        domain = self.mk_domain(CONFIG_PROTECT_MASK="/etc/env.d")
        # these are handed over to the triggers rather than kept in settings
        assert "CONFIG_PROTECT_MASK" not in domain.settings
        opts = domain._triggers.opts
        assert set(opts["CONFIG_PROTECT"]) == {"/usr/share/config", "/etc"}
        assert set(opts["CONFIG_PROTECT_MASK"]) == {"/etc/sandbox.d", "/etc/env.d"}

    def test_use_flag_parsing_enforcement(self, caplog):
        (self.pusedir / "a").write_text("*/* X:")
        assert ((packages.AlwaysTrue, ((), ())),) == self.mk_domain().pkg_use
        assert caplog.text == ""  # no problems with nothing after USE_EXPAND:
        caplog.clear()

        (self.pusedir / "a").write_text("*/* y $x")
        assert () == self.mk_domain().pkg_use
        assert "token $x is not a valid use flag" in caplog.text
        caplog.clear()

        (self.pusedir / "a").write_text("*/* y X: $z")
        assert () == self.mk_domain().pkg_use
        assert "token x_$z is not a valid use flag" in caplog.text
        caplog.clear()

    @pytest.mark.xfail(
        reason="pruning of tokens isn't yet implemented for package.keywords"
    )
    def test_package_keywords(self):
        (self.pkeywordsdir / "a").write_text(
            """
            # control case.
            dev-util/normal x86 ~amd64

            # all stable means x86 is redundant
            dev-util/stable x86 *

            # all unstable (~*) implicitly includes stable, so drop the x64
            dev-util/unstable ~* x64

            # ** matches everything, including no keywords.  the x is redundant
            dev-util/always amd64 ** x
            """
        )
        keys = self.mk_domain().pkg_accept_keywords
        assert keys == (
            (atom("dev-util/normal"), ("x86", "~amd64")),
            (atom("dev-util/test-stable"), ("*",)),
            (atom("dev-util/test-unstable"), ("~*")),
            # The '**' needs validation pkgcore internally translates this
            # into the correct restriction (AlwaysTrue)
            (atom("dev-util/test-unstable"), ("**")),
        )

    def test_config_api(self):
        assert_config_type(
            domain_mod.domain,
            typename="domain",
            types={
                "CBUILD": "str",
                "CCACHE_DIR": "str",
                "CFLAGS": "str",
                "CHOST": "str",
                "CTARGET": "str",
                "DISTCC_DIR": "str",
                "DISTCC_PATH": "str",
                "PATH": "str",
                "PORTAGE_TMPDIR": "str",
                "config_dir": "str",
                "prefix": "str",
                "profile": "ref:profile",
                "repos": "lazy_refs:repo",
                "root": "str",
                "vdb": "lazy_refs:repo",
            },
            positional=["profile", "repos", "vdb"],
            required=["repos", "profile", "vdb"],
            allow_unknowns=True,
        )
