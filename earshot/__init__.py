"""earshot：给听不见的模型用的一箱真乐器，和一只耳朵。
A crate of real instruments, and an ear, for models that cannot hear."""
from .crate import shelf, find, scene, path, get
__version__ = '0.2.0'
_BAND = ('Band', 'SR', 'level', 'loud', 'ride', 'room', 'master', 'write')
__all__ = ['shelf', 'find', 'scene', 'path', 'get', *_BAND]
def __getattr__(n):                                  # 演奏要的包很重，用到才加载
    if n in _BAND: from . import band; return getattr(band, n)
    raise AttributeError(n)
