__all__ = ("Syncer",)

from ..config.configurables import register
from . import base
from .http import HttpSyncer


@register(
    "syncer",
    "squashfs",
    args={
        "basedir": "str",
        "opts": "str",
        "path": "str",
        "uri": "str",
        "usersync": "bool",
    },
    required=["basedir", "uri"],
)
class Syncer(HttpSyncer):
    # _download and basename are HttpSyncer's; see the comment there.
    __slots__ = (
        "_download",
        "basename",
    )

    supported_uris = (
        ("sqfs+http://", 5),
        ("sqfs+https://", 5),
    )

    # TODO: verify gpg data if it exists
    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if uri.startswith(("sqfs+http://", "sqfs+https://")):
            return uri[5:]
        raise base.UriError(uri, "unsupported URI")
