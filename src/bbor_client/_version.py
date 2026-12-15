from importlib.metadata import version

import requests

__version__ = version("bbor_client")

# Sent with every request, so the server's logs show which client versions are in use
USER_AGENT = f"bborclient/{__version__} python-requests/{requests.__version__}"
