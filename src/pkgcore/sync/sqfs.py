__all__ = ("sqfs_syncer",)

from ..config.configurables import register
from . import base
from .http import http_syncer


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
class sqfs_syncer(http_syncer):
    supported_uris = (
        ("sqfs+http://", 5),
        ("sqfs+https://", 5),
    )

    @classmethod
    def parse_uri(cls, uri: str) -> str:
        if uri.startswith(("sqfs+http://", "sqfs+https://")):
            return uri[5:]
        raise base.UriError(uri, "unsupported URI")

    def _post_download(self, path):
        # TODO: verify gpg data if it exists
        super()._post_download(path)
