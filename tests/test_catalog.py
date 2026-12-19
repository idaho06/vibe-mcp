import json
from datetime import datetime
from pathlib import Path

from vibe_mcp import catalog
from vibe_mcp.config import Config

NOON = datetime(2026, 12, 20, 12, 0).timestamp()


def model(model_id: str, **kw: object) -> dict:
    return {
        "id": model_id,
        "aliases": [],
        "recommended": False,
        "max_context_length": 262144,
        "parameters": {"reasoning": ["low", "high"]},
        "capabilities": {"vision": False},
        **kw,
    }


def write_cache(home: Path, entries: dict[str, tuple[float, list[dict]]]) -> None:
    path = home / ".vibe" / "model_catalog_cache.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                key: {"stored_at_timestamp": at, "payload": {"models": models}}
                for key, (at, models) in entries.items()
            }
        )
    )


def test_it_lists_ids_aliases_thinking_levels_and_context(isolated_home: Path) -> None:
    write_cache(
        isolated_home,
        {
            "k": (
                NOON,
                [
                    model(
                        "mistral-5-0-flash",
                        aliases=["mistral-5-flash", "mistral-flash-5-0"],
                        max_context_length=1048576,
                        parameters={"reasoning": ["low", "high", "max"]},
                        capabilities={"vision": True},
                    ),
                    model("zai-glm-5-3"),
                ],
            )
        },
    )
    text = catalog.describe(Config(), isolated_home)
    assert (
        "mistral-5-0-flash (aliases: mistral-5-flash, mistral-flash-5-0)"
        " | thinking: low, high, max | ctx 1M | vision"
    ) in text
    assert "zai-glm-5-3 | thinking: low, high | ctx 256k" in text
    assert "vision" not in text.split("zai-glm-5-3")[1].splitlines()[0]
    assert "updated 2026-12-20" in text


def test_the_entry_with_the_newest_timestamp_wins(isolated_home: Path) -> None:
    write_cache(
        isolated_home,
        {"old": (NOON - 86400, [model("old-model")]), "new": (NOON, [model("new-model")])},
    )
    text = catalog.describe(Config(), isolated_home)
    assert "new-model" in text and "old-model" not in text


def test_it_marks_the_recommended_model_and_the_vibe_mcp_defaults(isolated_home: Path) -> None:
    write_cache(
        isolated_home,
        {
            "k": (
                NOON,
                [
                    model("big-1", aliases=["big"], recommended=True),
                    model("small-1", aliases=["small"]),
                ],
            )
        },
    )
    text = catalog.describe(Config(model="small", thinking="high"), isolated_home)
    big, small = (
        next(line for line in text.splitlines() if line.startswith(m)) for m in ("big-1", "small-1")
    )
    assert "recommended" in big and "default" not in big
    assert "default" in small and "recommended" not in small
    assert "vibe-mcp defaults: model small, thinking high" in text
    assert "thinking Vibe's own default" in catalog.describe(Config(), isolated_home)


def test_a_missing_cache_says_how_to_make_one(isolated_home: Path) -> None:
    text = catalog.describe(Config(), isolated_home)
    assert "model_catalog_cache.json" in text and "run vibe once" in text


def test_an_unreadable_or_odd_cache_gives_a_message_not_a_traceback(isolated_home: Path) -> None:
    path = isolated_home / ".vibe" / "model_catalog_cache.json"
    path.parent.mkdir(parents=True)
    for content in ("not json", "[]", "{}", '{"k": 3}', '{"k": {"payload": {"models": 5}}}'):
        path.write_text(content)
        assert "cannot use" in catalog.describe(Config(), isolated_home), content


def test_a_model_missing_optional_fields_is_still_listed(isolated_home: Path) -> None:
    write_cache(isolated_home, {"k": (NOON, [{"id": "bare"}, {"label": "no id"}])})
    text = catalog.describe(Config(), isolated_home)
    assert "bare" in text and "no id" not in text
