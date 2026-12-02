"""Render paired English and Simplified Chinese GFM from the canonical source."""

import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "docs" / "source"
METADATA = SOURCES.parent / "metadata.json"


def render(metadata):
    synchronized = metadata["synchronized_on"]
    commit = metadata["setup_verified_at"]
    for source in sorted(SOURCES.glob("*.json")):
        spec = json.loads(source.read_text(encoding="utf-8"))
        paths = spec["output"]
        for language in ("en", "zh"):
            expected = "\n\n".join(
                block["shared"] if "shared" in block else block[language]
                for block in spec["blocks"]
            ).rstrip() + "\n"
            stamp = (
                f"Languages synchronized {synchronized}. [CPU reference verification commit]({commit})."
                if language == "en" else
                f"中英文同步于 {synchronized}。[CPU 参考流程验证提交]({commit})。"
            )
            title, switch, body = expected.split("\n\n", 2)
            yield ROOT / paths[language], "\n\n".join((title, switch, stamp, body))


def build(check=False, dry_run=False):
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    date.fromisoformat(metadata["synchronized_on"])
    pages = dict(render(metadata))
    if dry_run:
        print(*(path.relative_to(ROOT) for path in pages), sep="\n")
        return
    stale = [path for path, body in pages.items()
             if not path.is_file() or path.read_text(encoding="utf-8") != body]
    if not stale:
        return
    if check:
        raise SystemExit("Regenerate with make docs: " + ", ".join(str(path.relative_to(ROOT)) for path in stale))

    metadata["synchronized_on"] = datetime.now(timezone.utc).date().isoformat()
    for path, body in render(metadata):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    METADATA.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    build(args.check, args.dry_run)
