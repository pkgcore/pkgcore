"""
Fixed version of snakeoil.dependant_methods.ForcedDepends that is ABC aware
"""

__all__ = ("ABCForcedDepends",)

import abc

from snakeoil.dependant_methods import ForcedDepends


class ABCForcedDepends(ForcedDepends, abc.ABCMeta):
    def __new__(cls, name, bases, d):
        obj = super().__new__(cls, name, bases, d)
        for func in vars(obj).values():
            raw = getattr(func, "sd_raw_func", None)
            if getattr(raw, "__isabstractmethod__", False):
                func.__isabstractmethod__ = True
        return obj
