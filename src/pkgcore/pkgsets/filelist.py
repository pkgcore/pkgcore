"""
pkgset based around loading a list of atoms from a world file
"""

__all__ = ("FileList", "WorldFile")

import contextlib

from snakeoil import klass
from snakeoil.fileutils import AtomicWriteFile, readlines_ascii

from .. import os_data
from ..config import errors
from ..config.configurables import register
from ..ebuild import const
from ..ebuild.atom import atom
from ..log import logger
from ..package.errors import InvalidDependency


@register(
    "pkgset",
    "file",
    doc="A newline delimited file listing all packages of this set",
    args={"gid": "int", "location": "str", "mode": "int", "config": "global_config"},
    required=["location"],
)
class FileList:
    error_on_subsets = True

    def __init__(self, location, config=None, gid=os_data.portage_gid, mode=0o644):
        self.path = location
        self.config = config
        self.gid = gid
        self.mode = mode
        # note that _atoms is generated on the fly.

    @klass.jit_attr
    def _atoms(self):
        return self._parse(frozenset())

    def _parse(self, seen):
        if self.path in seen:
            raise errors.ParsingError(
                f"pkgset {self.path!r} nests itself via nested set references"
            )
        seen = seen | {self.path}
        try:
            s = set()
            with contextlib.closing(readlines_ascii(self.path, True)) as lines:
                for x in lines:
                    if not x or x.startswith("#"):
                        continue
                    elif x.startswith("@"):
                        s.update(self._expand_subset(x[1:], seen))
                    else:
                        s.add(atom(x))
        except InvalidDependency as exc:
            raise errors.ParsingError(f"parsing {self.path!r}", exception=exc) from exc

        return s

    def _expand_subset(self, name, seen):
        pkgset = None
        if self.config is not None:
            try:
                pkgset = self.config.objects.pkgset[name]
            except KeyError:
                pkgset = None

        if pkgset is None:
            if self.error_on_subsets:
                raise errors.ParsingError(
                    f"set {name!r} referenced in pkgset {self.path!r} isn't a known pkgset"
                )
            logger.warning(
                f"set item {name!r} found in pkgset {self.path!r}: it will be wiped on update since portage/pkgcore store set items in a separate way"
            )
            return ()

        if isinstance(pkgset, FileList):
            return pkgset._parse(seen)
        return iter(pkgset)

    def __iter__(self):
        return iter(self._atoms)

    def __len__(self):
        return len(self._atoms)

    def __contains__(self, key):
        return key in self._atoms

    def add(self, atom_inst):
        self._atoms.add(atom_inst)

    def remove(self, atom_inst):
        self._atoms.remove(atom_inst)

    def flush(self):
        f = None
        try:
            f = AtomicWriteFile(self.path, gid=self.gid, perms=self.mode)
            f.write("\n".join(str(x) for x in sorted(self._atoms)))
            f.close()
        except:
            if f is not None:
                f.discard()
            raise


@register(
    "pkgset",
    "world",
    doc="Gentoo standard world format, typically at /var/lib/portage/world",
    args={"gid": "int", "location": "str", "mode": "int", "config": "global_config"},
)
class WorldFile(FileList):
    """Set of packages contained in the world file."""

    error_on_subsets = False

    def __init__(
        self,
        location=const.WORLD_FILE,
        config=None,
        gid=os_data.portage_gid,
        mode=0o644,
    ):
        FileList.__init__(self, location, config=config, gid=gid, mode=mode)

    def add(self, atom_inst):
        self._modify(atom_inst, FileList.add)

    def remove(self, atom_inst):
        self._modify(atom_inst, FileList.remove)

    def _modify(self, atom_inst, func):
        if atom_inst.slot:
            for slot in atom_inst.slot:
                if slot == "0":
                    new_atom_inst = atom(atom_inst.key)
                else:
                    new_atom_inst = atom(atom_inst.key + ":" + slot)
                func(self, new_atom_inst)
        else:
            atom_inst = atom(atom_inst.key)
            func(self, atom_inst)
