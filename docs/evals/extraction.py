"""Prescription reading accuracy and speed: `uv run python -m docs.evals.extraction`."""
import json
import re
import time
from pathlib import Path

from app import sarvam
from docs.evals.common import PACE_SECONDS, RESULTS, install, now

IMAGES = Path(__file__).parent / "prescriptions"


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.casefold())


def _find(name: str, found: list[dict]) -> dict | None:
    wanted = _key(name)
    return next((m for m in found if wanted in _key(m["name"]) or _key(m["name"]) == wanted), None)


def score(expected: list[dict], found: list[dict]) -> dict:
    """Per-field [right, total] and the list of mistakes. A missed medicine fails all its fields."""
    fields = {"name": [0, 0], "dose": [0, 0], "times": [0, 0], "not_daily": [0, 0]}
    wrong = []
    for want in expected:
        got = _find(want["name"], found)
        checks = {"name": got is not None,
                  "dose": bool(got) and _key(got["dose"]) == _key(want["dose"]),
                  "times": bool(got) and got["times"] == want["times"]}
        if not want["times"]:  # weekly / SOS: must not be rung every day
            checks["not_daily"] = bool(got) and got["times"] == []
        for field, ok in checks.items():
            fields[field][0] += ok
            fields[field][1] += 1
            if not ok:
                seen = "missing" if not got else got["name" if field == "name" else
                                                     "times" if field == "not_daily" else field]
                wrong.append(f"{want['name']} {field}: expected {want.get(field, want['times'])}, got {seen}")
    extra = [m["name"] for m in found if not any(_find(w["name"], [m]) for w in expected)]
    wrong += [f"extra medicine: {name}" for name in extra]
    return {"fields": fields, "wrong": wrong}


def main() -> None:
    watch = install()
    results = []
    for expected_path in sorted(IMAGES.glob("*.expected.json")):
        stem = expected_path.name.removesuffix(".expected.json")
        image = next(p for p in sorted(IMAGES.glob(f"{stem}.*")) if p != expected_path)
        watch.clear()
        retries, paced, started = watch.retries, watch.paced, time.perf_counter()
        try:
            found = sarvam.extract_prescription(image.read_bytes(), image.name)
            error = None
        except Exception as exc:  # one bad image must not stop the others
            found, error = [], f"{type(exc).__name__}: {exc}"
        result = {"image": image.name, "seconds": round(time.perf_counter() - started - (watch.paced - paced), 1),
                  "error": error, "retried": watch.retries > retries, "found": found,
                  **score(json.loads(expected_path.read_text())["medicines"], found)}
        results.append(result)
        print(f"{image.name:24} {result['seconds']:5}s {error or result['wrong'] or 'all correct'}", flush=True)
    if not results:
        raise SystemExit(f"no images with expected.json in {IMAGES}")

    lines = [f"# Prescription extraction, {now()}", "", "| image | seconds | name | dose | times | weekly/SOS not daily |",
             "|---|---|---|---|---|---|"]
    totals = {field: [0, 0] for field in results[0]["fields"]}
    for r in results:
        cells = []
        for field, (right, total) in r["fields"].items():
            totals[field][0] += right
            totals[field][1] += total
            cells.append(f"{right}/{total}" if total else "-")
        lines.append(f"| {r['image']} | {r['seconds']} | {' | '.join(cells)} |")
    lines.append("| **total** | | " + " | ".join(f"{a}/{b}" for a, b in totals.values()) + " |")
    lines += ["", f"Pacing: at least {PACE_SECONDS} s between requests (not counted). {watch.retries} retries after 429."]
    lines += ["", "## Mistakes", ""]
    lines += [f"- {r['image']}: {w}" for r in results for w in r["wrong"] + ([r["error"]] if r["error"] else [])] or ["None."]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "extraction.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
    (RESULTS / "extraction.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
