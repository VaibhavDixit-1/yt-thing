"""Unified, forgiving parser for config.md and yt-bookmarks.md with loud validation."""
from __future__ import annotations
import re
from typing import List, Tuple
from . import constants as C
from . import timeutil as T
from . import urls
from .models import Bookmark, Config

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
LIST_PREFIX = re.compile(r"^(\s*(?:[-*+]\s+)?(?:\[[ xX]\]\s+)?)(.*)$")
MD_LINK = re.compile(r"^\[((?:\\.|[^\]\\])*)\]\(([^)\s]+)\)(.*)$")
BARE_URL = re.compile(r"^(https?://\S+)(.*)$")
KV_LINE = re.compile(r"^\s*(?:[-*+]\s+)?`?([A-Za-z_]+)`?\s*:\s*(.*?)\s*$")
COMMENT_SPLIT = re.compile(r"(<!--.*|\s+//.*|^\s*//.*)$")


def esc(title: str) -> str:
    return title.replace("[", "\\[").replace("]", "\\]")


def unesc(title: str) -> str:
    return title.replace("\\[", "[").replace("\\]", "]")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "inbox"


def _strip_comment(line: str) -> tuple[str, str]:
    m = COMMENT_SPLIT.search(line)
    if not m:
        return line, ""
    return line[:m.start()], m.group(0)


# ---------------------------------------------------------------------- Config

def parse_config(text: str | None) -> tuple[Config, List[str], List[str]]:
    cfg = Config()
    warnings: List[str] = []
    notes: List[str] = []
    if not text:
        return cfg, warnings, notes

    raw_map: dict[str, str] = {}
    legacy_keys: List[str] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        clean, _ = _strip_comment(line)
        if not clean.strip() or clean.lstrip().startswith("#"):
            continue
        m = KV_LINE.match(clean)
        if not m:
            warnings.append(f"config.md line {line_no}: expected 'key: value', got '{clean.strip()}'")
            continue
        raw_key = m.group(1).lower()
        key = C.CONFIG_ALIASES.get(raw_key, raw_key)
        val = m.group(2).strip("` ")
        if key in C.LEGACY_CONFIG_KEYS:
            if key not in legacy_keys:
                legacy_keys.append(key)
            continue
        if key not in C.CONFIG_DEFAULTS:
            warnings.append(f"config.md line {line_no}: unknown setting '{raw_key}'")
            continue
        raw_map[key] = val
        _apply_config_val(cfg, key, val, line_no, warnings)

    if legacy_keys:
        notes.append(
            f"config.md has {len(legacy_keys)} retired v1 setting(s) (now automatic) — run 'yt config prune' to clean up"
        )
    cfg.raw = raw_map
    return cfg, warnings, notes


def _apply_config_val(cfg: Config, key: str, val: str, line_no: int, warnings: List[str]):
    if key == "daily_videos":
        try:
            n = int(float(val))
            if n < 0:
                raise ValueError
            cfg.daily_videos = n
        except ValueError:
            warnings.append(f"config.md line {line_no}: invalid integer '{val}' for {key}")
    elif key == "daily_budget":
        d = T.parse_dur(val, bare="m")
        if d is None or d < 0:
            warnings.append(f"config.md line {line_no}: invalid duration '{val}' for {key}")
        else:
            cfg.daily_budget = d
    elif key == "day_start":
        tm = T.parse_time(val)
        if tm is None:
            warnings.append(f"config.md line {line_no}: invalid time '{val}' for day_start (use HH:MM)")
        else:
            cfg.day_start = tm
    elif key == "rest_day":
        if not val:
            cfg.rest_day = ""
        else:
            wd = T.norm_weekday(val)
            if wd is None:
                warnings.append(f"config.md line {line_no}: invalid weekday '{val}' for rest_day")
            else:
                cfg.rest_day = wd
    elif key == "refresh_hours":
        try:
            h = float(val)
            if h < 0:
                raise ValueError
            cfg.refresh_hours = h
        except ValueError:
            warnings.append(f"config.md line {line_no}: invalid number '{val}' for refresh_hours")
    elif key == "on_complete":
        v = val.lower()
        if v not in C.ON_COMPLETE_VALUES:
            warnings.append(f"config.md line {line_no}: invalid on_complete '{val}' (use keep, archive, or loop)")
        else:
            cfg.on_complete = v
    elif key in ("auto_open", "prompt"):
        b = T.parse_bool(val)
        if b is None:
            warnings.append(f"config.md line {line_no}: invalid on/off value '{val}' for {key}")
        else:
            setattr(cfg, key, b)


def set_config_key(text: str | None, key: str, value: str) -> str:
    key = C.CONFIG_ALIASES.get(key.lower(), key.lower())
    lines = (text or "").splitlines()
    replaced = False
    out = []
    for line in lines:
        clean, comment = _strip_comment(line)
        m = KV_LINE.match(clean)
        if m and C.CONFIG_ALIASES.get(m.group(1).lower(), m.group(1).lower()) == key:
            out.append(f"{key}: {value}{comment}")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        if out and out[-1].strip():
            out.append("")
        out.append(f"{key}: {value}")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------- Bookmarks

def _match_link(rest: str):
    m = MD_LINK.match(rest)
    if m:
        return unesc(m.group(1)), m.group(2), m.group(3)
    m = BARE_URL.match(rest)
    if m:
        return "", m.group(1), m.group(2)
    return None


def _parse_days(val: str, line_no: int, warnings: List[str], label: str) -> List[str] | None:
    parts = [p.strip() for p in val.split(",") if p.strip()]
    if not parts:
        warnings.append(f"{label} line {line_no}: empty days value")
        return None
    out = []
    for p in parts:
        wd = T.norm_weekday(p)
        if wd is None:
            warnings.append(f"{label} line {line_no}: invalid weekday '{p}' in days")
            return None
        if wd not in out:
            out.append(wd)
    return out


def _apply_kv_setting(target: dict, key: str, val: str, line_no: int, warnings: List[str], label: str):
    if key == "mode":
        v = val.lower()
        if v not in C.MODE_VALUES:
            warnings.append(f"{label} line {line_no}: invalid mode '{val}' (use ordered or shuffle)")
        else:
            target["mode"] = v
    elif key == "daily":
        v = val.lower().removesuffix("/day")
        if v.isdigit() and int(v) >= 1:
            target["daily"] = int(v)
        else:
            warnings.append(f"{label} line {line_no}: invalid daily count '{val}'")
    elif key == "target":
        d = T.parse_dur(val)
        if d is None or d <= 0:
            warnings.append(f"{label} line {line_no}: invalid target duration '{val}' (needs unit like 30m or 1h)")
        else:
            target["target"] = d
    elif key == "due":
        d = T.parse_date(val)
        if d is None:
            warnings.append(f"{label} line {line_no}: invalid date '{val}' for due (use YYYY-MM-DD)")
        else:
            target["due"] = d
    elif key == "days":
        ds = _parse_days(val, line_no, warnings, label)
        if ds is not None:
            target["days"] = ds
    elif key == "from":
        if val.isdigit() and int(val) >= 1:
            target["from_n"] = int(val)
        else:
            warnings.append(f"{label} line {line_no}: invalid 'from' number '{val}'")
    elif key == "on_complete":
        v = val.lower()
        if v not in C.ON_COMPLETE_VALUES:
            warnings.append(f"{label} line {line_no}: invalid on_complete '{val}' (use keep, archive, or loop)")
        else:
            target["on_complete"] = v


def parse_tokens(tokens: List[str], line_no: int, warnings: List[str], label: str = "yt-bookmarks.md") -> dict:
    """Unified forgiving token parser supporting both 'key val' and 'key: val'."""
    out: dict = {}
    i = 0
    while i < len(tokens):
        raw = tokens[i]
        low = raw.lower()

        # key:value or key: value
        if ":" in low:
            k_part, v_part = low.split(":", 1)
            k_norm = {"by": "due", "count": "daily", "pace": "target"}.get(k_part, k_part)
            if k_norm in ("mode", "daily", "target", "due", "days", "from", "on_complete"):
                if v_part:
                    _apply_kv_setting(out, k_norm, v_part, line_no, warnings, label)
                    i += 1
                    continue
                if i + 1 < len(tokens):
                    _apply_kv_setting(out, k_norm, tokens[i + 1], line_no, warnings, label)
                    i += 2
                    continue
                warnings.append(f"{label} line {line_no}: missing value after '{raw}'")
                i += 1
                continue

        # two-word key value forms: due/by, days, from, target, daily, mode, on_complete
        k_norm = {"by": "due"}.get(low, low)
        if k_norm in C.LEGACY_BOOKMARK_KEYS and i + 1 < len(tokens):
            i += 2
            continue
        if k_norm in ("due", "days", "from", "target", "daily", "mode", "on_complete"):
            if i + 1 < len(tokens):
                _apply_kv_setting(out, k_norm, tokens[i + 1], line_no, warnings, label)
                i += 2
            else:
                warnings.append(f"{label} line {line_no}: missing value after '{raw}'")
                i += 1
            continue

        # single-word tokens
        if low in C.MODE_VALUES:
            out["mode"] = low
        elif low in C.ON_COMPLETE_VALUES:
            out["on_complete"] = low
        elif low in ("reverse", "pause"):
            out[low] = True
        elif low.endswith("/day") and low[:-4].isdigit() and int(low[:-4]) >= 1:
            out["daily"] = int(low[:-4])
        elif low.isdigit() and int(low) >= 1:
            out["daily"] = int(low)
        else:
            d = T.parse_dur(low)
            if d and d > 0:
                out["target"] = d
            else:
                warnings.append(f"{label} line {line_no}: unknown token '{raw}'")
        i += 1
    return out


def parse_bookmarks(text: str | None, cfg: Config) -> tuple[List[Bookmark], List[str]]:
    warnings: List[str] = []
    if not text:
        return [], warnings

    lines = text.splitlines()
    stack: List[dict] = []
    out: List[Bookmark] = []
    first_line: dict[str, int] = {}

    for idx, line in enumerate(lines):
        line_no = idx + 1
        h = HEADING.match(line)
        if h:
            level = len(h.group(1))
            name = re.sub(r"\s*#+\s*$", "", h.group(2)).strip()
            while stack and stack[-1]["level"] >= level:
                stack.pop()
            inherited = dict(stack[-1]["area_settings"]) if stack else {}
            stack.append({"level": level, "name": name, "area_settings": inherited, "seen_link": False})
            continue

        clean, _ = _strip_comment(line)
        if not clean.strip():
            continue

        prefix, rest = LIST_PREFIX.match(line).groups()
        link = _match_link(rest)
        if not link:
            clean_rest, _ = _strip_comment(clean)
            kv = KV_LINE.match(clean_rest)
            if kv and stack and not stack[-1]["seen_link"]:
                key = {"by": "due"}.get(kv.group(1).lower(), kv.group(1).lower())
                val = kv.group(2).strip("` ")
                if key in C.LEGACY_BOOKMARK_KEYS:
                    continue
                if key in C.AREA_KEYS:
                    _apply_kv_setting(stack[-1]["area_settings"], key, val, line_no, warnings, "yt-bookmarks.md")
                else:
                    warnings.append(f"yt-bookmarks.md line {line_no}: unknown area setting '{kv.group(1)}'")
            continue

        title, url, remainder = link
        try:
            ref = urls.parse(url)
        except ValueError as e:
            warnings.append(f"yt-bookmarks.md line {line_no}: {e}")
            continue

        if stack:
            stack[-1]["seen_link"] = True

        if ref.id in first_line:
            warnings.append(f"yt-bookmarks.md line {line_no}: duplicate of line {first_line[ref.id]}, ignored")
            continue
        first_line[ref.id] = line_no

        tokens_part, comment = _strip_comment(remainder)
        line_opts = parse_tokens(tokens_part.split(), line_no, warnings)
        area = stack[-1]["name"] if stack else C.INBOX_AREA
        area_opts = dict(stack[-1]["area_settings"]) if stack else {}

        merged = {"mode": "ordered", "on_complete": cfg.on_complete}
        merged.update(area_opts)
        merged.update(line_opts)

        explicit = bool(line_opts or any(k in area_opts for k in ("daily", "target", "due", "days", "mode")))
        out.append(
            Bookmark(
                key=ref.id,
                kind=ref.kind,
                title=title,
                area=area,
                tag=slug(area),
                line_no=idx,
                prefix=prefix,
                canon=urls.canonical(ref),
                orig_url=url,
                tokens_raw=tokens_part.strip(),
                comment=comment,
                mode=merged.get("mode", "ordered"),
                daily=merged.get("daily"),
                target=merged.get("target"),
                due=merged.get("due"),
                days=list(merged.get("days", [])),
                from_n=merged.get("from_n"),
                reverse=bool(merged.get("reverse", False)),
                pause=bool(merged.get("pause", False)),
                on_complete=merged.get("on_complete", cfg.on_complete),
                has_explicit_schedule=explicit,
            )
        )
    return out, warnings


def render_bookmarks(
    bookmarks: List[Bookmark],
    text: str,
    titles: dict[str, str],
    archive_keys: set[str],
    day_iso: str,
) -> str:
    lines = text.splitlines()
    archived: List[str] = []
    for bm in bookmarks:
        title = bm.title if bm.has_good_title() else (titles.get(bm.key) or "")
        if not title and bm.key not in archive_keys:
            continue
        title = title or bm.key
        tok_part = f" {bm.tokens_raw}" if bm.tokens_raw else ""
        if bm.key in archive_keys:
            toks = bm.tokens_raw.split()
            if "pause" not in [t.lower() for t in toks]:
                tok_part = f"{tok_part} pause"
            archived.append(f"{bm.prefix}[{esc(title)}]({bm.canon}){tok_part} {C.ARCHIVE_COMMENT.format(date=day_iso)}")
            lines[bm.line_no] = None  # type: ignore[assignment]
        else:
            new_line = f"{bm.prefix}[{esc(title)}]({bm.canon}){tok_part}{bm.comment}"
            if new_line != lines[bm.line_no]:
                lines[bm.line_no] = new_line

    kept = [l for l in lines if l is not None]
    if archived:
        while kept and not kept[-1].strip():
            kept.pop()
        if C.DONE_HEADING not in kept:
            kept += ["", C.DONE_HEADING]
        kept += archived + [""]
    result = "\n".join(kept)
    return result if result.endswith("\n") else result + "\n"


def add_line(text: str, area: str, title: str, canon: str, tokens_str: str = "") -> str:
    lines = text.splitlines()
    tok = f" {tokens_str.strip()}" if tokens_str.strip() else ""
    new_line = f"- [{esc(title)}]({canon}){tok}"
    start = None
    for i, l in enumerate(lines):
        h = HEADING.match(l)
        if h and re.sub(r"\s*#+\s*$", "", h.group(2)).strip().lower() == area.lower():
            start = i
            break
    if start is None:
        while lines and not lines[-1].strip():
            lines.pop()
        out = lines + (["", f"## {area}", new_line, ""] if lines else [f"## {area}", new_line, ""])
        return "\n".join(out)
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if HEADING.match(lines[j]):
            end = j
            break
    k = end
    while k > start + 1 and not lines[k - 1].strip():
        k -= 1
    lines.insert(k, new_line)
    return "\n".join(lines) + "\n"


def update_line_tokens(text: str, bm: Bookmark, title: str, new_tokens: str) -> str:
    lines = text.splitlines()
    tok_part = f" {new_tokens.strip()}" if new_tokens.strip() else ""
    display = title or bm.title or bm.key
    lines[bm.line_no] = f"{bm.prefix}[{esc(display)}]({bm.canon}){tok_part}{bm.comment}"
    return "\n".join(lines) + "\n"


def remove_line(text: str, bm: Bookmark) -> str:
    lines = text.splitlines()
    del lines[bm.line_no]
    return "\n".join(lines) + ("\n" if lines else "")
