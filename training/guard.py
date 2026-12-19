"""guard.py — refuse to train on a model or data that has not been cleared. No torch needed."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check_model(name: str, allow_unlisted: bool = False) -> str:
    cfg = json.loads((HERE / "allowed_models.json").read_text())
    if name in cfg["allowed"] or Path(name).exists() and Path(name).name in cfg["allowed"]:
        return f"ok: {name} ({cfg['allowed'].get(name, {}).get('license', '?')})"
    why = cfg["not_verified"].get(name, "not on the allowed list")
    if allow_unlisted:
        return f"WARNING: {name} is not cleared ({why}); continuing because --allow-unlisted-model was given"
    raise SystemExit(f"refusing to train {name}: {why}. Add it to allowed_models.json after reading its license, or pass --allow-unlisted-model.")


def check_data(jsonl: Path) -> str:
    man = jsonl.with_suffix(".manifest.json")
    if not man.exists():
        raise SystemExit(f"{man} missing: build the data with harness/sft_export.py so every source book's license is recorded")
    m = json.loads(man.read_text())
    bad = [b for b, info in m["books_used"].items() if not info["train_ok"]]
    if bad:
        raise SystemExit(f"data uses books whose license does not allow training: {bad}")
    return f"ok: {m['rows']} rows; books used: {sorted(m['books_used']) or 'none (rows contain no book text)'}"
