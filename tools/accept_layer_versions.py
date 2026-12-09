"""Accept the CURRENT version of every file in the layer manifest, under a person's name.

Run it on purpose: it re-hashes each listed file and writes your name and today's date, so a file
that changed since the last acceptance becomes accepted again. Without it the layer door denies it.

  python3 tools/accept_layer_versions.py --name "Ana"
  python3 tools/accept_layer_versions.py --name "Ana" --add knowledge knowledge/decisions/x.md
"""

import argparse
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "config" / "layer-versions.json"
NAME = re.compile(r"[A-Za-z0-9@_. -]{1,64}")  # the same shape the Rust door accepts
LAYERS = ("identity", "workflow", "knowledge", "capabilities", "governance")


def _write_atomic(path, text):
    """Write through a temp file in the same folder, so a crash never leaves a half-written manifest."""
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=".layer-versions-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def accept(manifest_path, name, additions, root=ROOT, only=None):
    """Record the current hash, name and date. `only` (a set of (layer, path)) limits which entries are
    updated; None updates every listed file. Returns how many entries were updated."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    layers = manifest.setdefault("layers", {})
    for layer, path in additions:
        entries = layers.setdefault(layer, [])
        if all(entry["path"] != path for entry in entries):
            entries.append({"path": path})
    today, updated = datetime.now(timezone.utc).strftime("%Y-%m-%d"), 0
    for layer, entries in layers.items():
        for entry in entries:
            if only is None or (layer, entry["path"]) in only:
                entry.update(sha256=hashlib.sha256((root / entry["path"]).read_bytes()).hexdigest(),
                             accepted_by=name, accepted_at=today)
                updated += 1
    manifest.pop("_note", None)
    _write_atomic(manifest_path, json.dumps(manifest, indent=2) + "\n")
    return updated


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True)
    parser.add_argument("--add", nargs=2, action="append", default=[], metavar=("LAYER", "PATH"))
    parser.add_argument("--manifest", default=str(MANIFEST))
    args = parser.parse_args(argv)
    if not NAME.fullmatch(args.name) or any(layer not in LAYERS for layer, _ in args.add):
        parser.error(f"name must match {NAME.pattern}; layers are {', '.join(LAYERS)}")
    print(f"Accepted {accept(args.manifest, args.name, args.add)} file(s) as {args.name}.")


if __name__ == "__main__":
    main()
