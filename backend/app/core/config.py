import os
import re
from urllib.parse import urlsplit


def frontend_origin(value: str) -> str:
    if value == "http://localhost:5173":
        return value
    if re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", value):
        origin = urlsplit(value)
        if origin.hostname and origin.port != 0:
            return value
    raise ValueError("Set FRONTEND_ORIGIN to one HTTPS origin without a trailing slash")


FRONTEND_ORIGIN = frontend_origin(os.getenv("FRONTEND_ORIGIN", "http://localhost:5173"))
