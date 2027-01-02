"""Read TOML with stdlib tomllib; write the flat subset yt uses."""
from __future__ import annotations

import datetime as dt
import json
import re
import tomllib

_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+\Z")


def load(text: str) -> dict:
    return tomllib.loads(text)


def key(name: str) -> str:
    return name if _BARE_KEY.match(name) else json.dumps(name)


def header(*parts: str, array: bool = False) -> str:
    inner = ".".join(key(p) for p in parts)
    return f"[[{inner}]]" if array else f"[{inner}]"


def value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(value(x) for x in v) + "]"
    raise TypeError(f"cannot write {type(v).__name__} to TOML")


def dumps(top: dict, sections=()) -> str:
    """top: bare key/values. sections: (header, body) pairs, header from header()."""
    lines = [f"{key(k)} = {value(v)}" for k, v in top.items()]
    for head, body in sections:
        lines += ["", head] + [f"{key(k)} = {value(v)}" for k, v in body.items()]
    return "\n".join(lines) + "\n"
