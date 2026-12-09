"""One-shot local verifier entry point; the caller is the trusted coordinator."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import uuid

from .candidate import build_records
from .contracts import ContractError, record_digest
from .executor import RESULT_SCHEMA, execute

_MAX_INPUT = 65_536


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("input: duplicate key")
        result[key] = value
    return result


def _load(path: str):
    try:
        with open(path, "rb") as source:
            data = source.read(_MAX_INPUT + 1)
        if len(data) > _MAX_INPUT:
            raise ContractError("input: too large")
        return json.loads(data.decode("utf-8"), object_pairs_hook=_unique_pairs, parse_constant=lambda _: (_ for _ in ()).throw(ContractError("input: invalid number")))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ContractError("input: unavailable or invalid") from exc


def _persist(root: str, result: dict) -> Path:
    # The output root must be provided by the trusted operator, not issue text.
    output_root = Path(root)
    if not output_root.is_dir() or output_root.is_symlink():
        raise OSError("output root unavailable")
    run_directory = output_root / result["run_id"]
    run_directory.mkdir(mode=0o700)
    path = run_directory / "result.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as destination:
        json.dump(result, destination, sort_keys=True, indent=2)
        destination.write("\n")
        destination.flush()
        os.fsync(destination.fileno())
    return path


def _build(spec_path: str, out_dir: str) -> int:
    try:
        spec = _load(spec_path)
        if not isinstance(spec, dict) or not {"origin", "recipe", "approver", "finding_label", "revision", "repository", "issue"} == set(spec):
            raise ContractError("spec: unexpected or missing fields")
        records = build_records(spec["origin"], spec["recipe"], spec["approver"],
                                finding_label=spec["finding_label"], revision=spec["revision"],
                                repository=spec["repository"], issue=spec["issue"])
    except ContractError:
        print("Cannot build the verification records.", file=sys.stderr)
        return 3
    try:
        root = Path(out_dir)
        if not root.is_dir() or root.is_symlink():
            raise OSError("output directory unavailable")
        for name, record in records.items():
            with open(root / f"{name}.json", "x", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600)) as destination:
                json.dump(record, destination, sort_keys=True, indent=2)
                destination.write("\n")
    except OSError:
        print("Unable to write the records.", file=sys.stderr)
        return 4
    print(json.dumps({
        "approval_id": records["approval"]["approval_id"], "request_id": records["request"]["request_id"],
        "target_sha256": records["approval"]["scope"]["target_sha256"],
        "recipe_sha256": records["approval"]["scope"]["recipe_sha256"], "out_dir": out_dir,
    }))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run one explicitly approved synthetic lab verification")
    subcommands = parser.add_subparsers(dest="command", required=True)
    digest = subcommands.add_parser("digest", help="Compute the approval digest for a JSON record")
    digest.add_argument("--file", required=True)
    verify = subcommands.add_parser("verify", help="Verify using records supplied by the trusted coordinator")
    for name in ("request", "approval", "target", "recipe", "output-dir"):
        verify.add_argument(f"--{name}", required=True)
    build = subcommands.add_parser("build", help="Assemble the four records for a trusted coordinator")
    build.add_argument("--spec", required=True)
    build.add_argument("--out-dir", required=True)
    args = parser.parse_args(argv)
    if args.command == "build":
        return _build(args.spec, args.out_dir)
    if args.command == "digest":
        try:
            print(record_digest(_load(args.file)))
            return 0
        except ContractError:
            print("Cannot digest the supplied JSON record.", file=sys.stderr)
            return 3

    try:
        result = execute(_load(args.request), _load(args.approval), _load(args.target), _load(args.recipe))
    except ContractError:
        # Inputs may be untrusted; do not copy their values or exception text.
        result = {
            "schema": RESULT_SCHEMA,
            "run_id": str(uuid.uuid4()),
            "status": "blocked",
            "reason": "invalid_or_unapproved_input_or_host",
            "limitations": ["No verification requests were sent by this run."],
        }
    try:
        path = _persist(args.output_dir, result)
    except OSError:
        print("Unable to persist verification result.", file=sys.stderr)
        return 4
    print(json.dumps({"run_id": result["run_id"], "status": result["status"], "result_path": str(path)}))
    return 0 if result["status"] in ("confirmed", "not_reproduced") else 3 if result["status"] == "blocked" else 2


if __name__ == "__main__":
    raise SystemExit(main())
