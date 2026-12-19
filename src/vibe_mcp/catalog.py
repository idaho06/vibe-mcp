"""The models Vibe offers, read from its own catalog cache (it has no command that lists them)."""

import json
from datetime import datetime
from pathlib import Path

from vibe_mcp.config import Config

CACHE = Path(".vibe") / "model_catalog_cache.json"


def _newest(data: object) -> tuple[float, list[dict]]:
    """(timestamp, models) of the cache entry stored last; the cache has one entry per account."""
    best: tuple[float, list[dict]] | None = None
    for entry in data.values() if isinstance(data, dict) else ():
        payload = entry.get("payload") if isinstance(entry, dict) else None
        models = payload.get("models") if isinstance(payload, dict) else None
        stored = entry.get("stored_at_timestamp", 0) if isinstance(entry, dict) else 0
        if isinstance(models, list) and (best is None or stored > best[0]):
            best = (stored, [m for m in models if isinstance(m, dict) and m.get("id")])
    if best is None:
        raise ValueError("no model list in it")
    return best


def _context(length: object) -> str:
    if not isinstance(length, int):
        return ""
    return f" | ctx {length >> 20}M" if length >= 1 << 20 else f" | ctx {length >> 10}k"


def _line(model: dict, cfg: Config) -> str:
    names = [model["id"], *(model.get("aliases") or [])]
    aliases = f" (aliases: {', '.join(names[1:])})" if names[1:] else ""
    levels = ", ".join((model.get("parameters") or {}).get("reasoning") or ()) or "none listed"
    flags = []
    if (model.get("capabilities") or {}).get("vision"):
        flags.append("vision")
    if model.get("recommended"):
        flags.append("recommended")
    if cfg.model in names:
        flags.append("default")
    parts = [f"{model['id']}{aliases}", f"thinking: {levels}"]
    return (
        " | ".join(parts)
        + _context(model.get("max_context_length"))
        + "".join(f" | {flag}" for flag in flags)
    )


def describe(cfg: Config, home: Path | None = None) -> str:
    """One line per model with its thinking levels, then the vibe-mcp defaults and cache date."""
    path = (home or Path.home()) / CACHE
    try:
        stored, models = _newest(json.loads(path.read_text()))
        lines = [_line(m, cfg) for m in models]
        day = datetime.fromtimestamp(stored).date().isoformat()
    except FileNotFoundError:
        return f"no Vibe model catalog at {path}; run vibe once to create it"
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        return f"cannot use Vibe's model catalog {path}: {exc}"
    thinking = cfg.thinking or "Vibe's own default"
    lines.append(f"vibe-mcp defaults: model {cfg.model}, thinking {thinking}")
    lines.append(f"from Vibe's catalog cache, updated {day}; run vibe to refresh it")
    return "\n".join(lines)
