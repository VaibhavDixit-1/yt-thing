"""config.toml: global settings."""
from __future__ import annotations

from . import constants as C
from . import fileformats
from . import timeutil as T
from .models import Config


def load(text: str | None) -> tuple[Config, dict, list[str]]:
    """Return (config, values as written in the file, warnings)."""
    cfg = Config()
    values = fileformats.load(text) if text else {}
    warns: list[str] = []
    for name, raw in values.items():
        if name not in C.CONFIG_DEFAULTS:
            warns.append(f"config.toml: unknown setting '{name}'")
            continue
        try:
            _apply(cfg, name, coerce(name, raw))
        except ValueError as e:
            warns.append(f"config.toml: {name}: {e}")
    return cfg, values, warns


def _apply(cfg: Config, name: str, val) -> None:
    if name == "daily_minutes":
        cfg.daily_budget = val * 60
    elif name == "day_start":
        cfg.day_start = T.parse_time(val)
    else:
        setattr(cfg, name, val)


def coerce(name: str, raw):
    """Validate and convert one value. Raises ValueError with a short reason."""
    if name == "daily_videos":
        return _whole(raw, 0)
    if name == "daily_minutes":
        if isinstance(raw, str) and not raw.strip().isdigit():
            sec = T.parse_dur(raw, bare="m")
            if sec is None:
                raise ValueError(f"invalid duration '{raw}' (try 90, 90m or 2h)")
            return sec // 60
        return _whole(raw, 0)
    if name == "day_start":
        if T.parse_time(str(raw)) is None:
            raise ValueError(f"invalid time '{raw}' (use HH:MM)")
        return str(raw).strip()
    if name == "rest_day":
        text = str(raw).strip().lower()
        if not text:
            return ""
        weekday = T.norm_weekday(text)
        if weekday is None:
            raise ValueError(f"invalid weekday '{raw}' (use mon..sun or blank)")
        return weekday
    if name == "refresh_hours":
        try:
            hours = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"invalid number '{raw}'") from None
        if hours < 0:
            raise ValueError(f"must be 0 or more, got '{raw}'")
        return hours
    if name == "on_complete":
        text = str(raw).strip().lower()
        if text not in C.ON_COMPLETE_VALUES:
            raise ValueError(f"invalid '{raw}' (use keep, archive or loop)")
        return text
    if name in ("auto_open", "prompt"):
        flag = T.parse_bool(raw)
        if flag is None:
            raise ValueError(f"invalid on/off value '{raw}'")
        return flag
    raise ValueError(f"unknown setting '{name}'")


def _whole(raw, minimum: int) -> int:
    if isinstance(raw, bool):
        raise ValueError(f"expected a whole number, got '{raw}'")
    try:
        n = int(str(raw).strip())
    except ValueError:
        raise ValueError(f"invalid whole number '{raw}'") from None
    if n < minimum:
        raise ValueError(f"must be at least {minimum}, got {n}")
    return n


def set_value(text: str | None, name: str, raw_text: str) -> str:
    """Return the whole config file with one setting changed. Raises ValueError."""
    data = fileformats.load(text) if text else {}
    data[name] = coerce(name, raw_text)
    top = {k: data.get(k, default) for k, default in C.CONFIG_DEFAULTS.items()}
    top.update({k: v for k, v in data.items() if k not in C.CONFIG_DEFAULTS})
    return fileformats.dumps(top)


def template() -> str:
    return "# yt settings. Change one with: yt config KEY VALUE\n" + fileformats.dumps(dict(C.CONFIG_DEFAULTS))
