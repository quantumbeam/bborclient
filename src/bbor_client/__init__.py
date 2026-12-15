import warnings

from ._version import __version__
from .client import BBORClient

# Every deprecation in bborclient is a DeprecationWarning starting with "bborclient: ".
# Python shows a DeprecationWarning only when the line that triggers it is in __main__, so
# a user reaching bborclient through their own module would never see it; this shows ours
# wherever the line is, once per line, and leaves other packages' warnings alone.
warnings.filterwarnings("default", message=r"bborclient: ", category=DeprecationWarning)

__all__ = [
    "BBORClient",
    "__version__",
]
