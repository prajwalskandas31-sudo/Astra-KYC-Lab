"""Astra Voice server."""

import os

# docker compose passes unset settings through as empty strings; treat those as "not set" so defaults apply.
for _name in [k for k, v in os.environ.items() if v == ""]:
    del os.environ[_name]
