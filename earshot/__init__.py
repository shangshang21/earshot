"""earshot：给听不见的模型用的一箱真乐器，和一只耳朵。
A crate of real instruments, and an ear, for models that cannot hear."""
from .band import Band, SR, level, loud, ride, room, master, write
from .crate import shelf, find, scene, path, get
__version__ = '0.1.0'
