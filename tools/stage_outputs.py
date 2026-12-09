#!/usr/bin/env python3
"""Bounded artifact I/O. The agent selects stages; this module never runs them."""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys


STAGES = ("00_discover", "01_triage", "02_spec", "03_plan", "04_testdata",
          "05_patch", "06_recheck", "07_report")
PRIMARY = ("brief.md", "brief.md", "spec.md", "plan.md", "testdata.md",
           "patch.md", "recheck.md", "report.md")
ROLES = ({}, {"discover": 0}, {"triage": 1, "original": 0},
         {"spec": 2}, {"spec": 2, "plan": 3, "original": 0},
         {"plan": 3, "spec": 2, "testdata": 4},
         {"original": 0, "testdata": 4, "patch": 5},
         {"discover": 0, "accepted-recheck": 6})
MAX_PATH = 512
MAX_FILE = 1_048_576
MAX_INPUTS = 16
MARKER = "\n## Handoff\n```json\n"
END = "\n```\n"


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("invalid app or finding ID")
    return value


def run_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("invalid assessment run ID")
    return value


def relative_path(value):
    if (not isinstance(value, str) or not 0 < len(value) <= MAX_PATH
            or not re.fullmatch(r"[A-Za-z0-9_./-]+", value)
            or any(part in {"", ".", ".."} for part in value.split("/"))):
        raise ValueError("invalid canonical relative path")
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reference(value):
    if not isinstance(value, dict) or set(value) != {"path", "sha256"}:
        raise ValueError("reference needs exact path and digest")
    relative_path(value["path"])
    if not isinstance(value["sha256"], str) or not re.fullmatch(
            r"[a-f0-9]{64}", value["sha256"]):
        raise ValueError("invalid evidence digest")
    return value


def output_directory(app, run, stage, revision, finding=None):
    identifier(app)
    run_id(run)
    if stage not in STAGES or not isinstance(revision, str) or not re.fullmatch(
            r"r(?:000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})", revision):
        raise ValueError("invalid stage or revision")
    index = STAGES.index(stage)
    parts = ["pipeline", stage, "output", app, run]
    if 2 <= index <= 6:
        parts += ["findings", identifier(finding)]
    elif finding is not None:
        raise ValueError("finding not allowed for aggregate stage")
    return "/".join(parts + [revision])


class OutputStore:
    def __init__(self, root):
        self.root = Path(root).absolute()
        if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
            raise OSError("safe artifact access requires POSIX no-follow support")

    @contextmanager
    def directory(self, path="", *, create=False):
        """Keep every ancestor pinned to an open no-follow directory descriptor."""
        components = list(self.root.parts[1:])
        if path:
            components += relative_path(path).split("/")
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
        try:
            for index, component in enumerate(components):
                if create and index >= len(self.root.parts) - 1:
                    try:
                        os.mkdir(component, 0o700, dir_fd=fd)
                    except FileExistsError:
                        pass
                child = os.open(component, os.O_RDONLY | os.O_DIRECTORY |
                                os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = child
            yield fd
        finally:
            os.close(fd)

    def read(self, path):
        relative_path(path)
        if any(part in {"benchmark", "tier2-v3-pilot"} for part in path.split("/")):
            raise ValueError("excluded reference material is not stage input")
        parent, _, name = path.rpartition("/")
        with self.directory(parent) as directory:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=directory)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE:
                    raise ValueError("artifact must be a bounded regular file")
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    data = stream.read(MAX_FILE + 1)
                if len(data) > MAX_FILE:
                    raise ValueError("artifact exceeds size limit")
                return data
            finally:
                os.close(fd)

    def checked(self, ref):
        reference(ref)
        data = self.read(ref["path"])
        if digest(data) != ref["sha256"]:
            raise ValueError("artifact digest mismatch")
        return data

    def scope(self, app, run, mode, scope_ref):
        if mode not in {"running-application", "source-only"}:
            raise ValueError("invalid assessment mode")
        reference(scope_ref)
        if not scope_ref["path"].startswith("knowledge/decisions/"):
            raise ValueError("scope must reference a durable knowledge decision")
        record = json.loads(self.checked(scope_ref))
        required = {"app_id", "assessment_run_id", "mode", "owner",
                    "target", "scope", "approval"}
        if not isinstance(record, dict) or set(record) != required:
            raise ValueError("invalid scope decision shape")
        if (record["app_id"], record["assessment_run_id"], record["mode"]) != (
                app, run, mode):
            raise ValueError("scope identity mismatch")
        owner = record["owner"]
        if (not isinstance(owner, str) or not owner.strip()
                or owner.casefold() in {"not named", "unknown", "none", "not recorded"}):
            raise ValueError("scope owner is missing")
        owner_path = f"knowledge/apps/{app}/index.md"
        text = self.read(owner_path).decode("utf-8")
        match = re.search(r"^Owner who merges:\s*(.+)$", text, re.M)
        if not match or not re.match(re.escape(owner) + r"(?=$|[ \t.,;(])", match[1].strip()):
            raise ValueError("scope owner does not match app index")
        with self.directory("knowledge/apps") as directory:
            collisions = [name for name in os.listdir(directory)
                          if name.casefold() == app.casefold()]
        if collisions != [app]:
            raise ValueError("app registration is absent or ambiguous")
        for field in ("target", "scope"):
            if not isinstance(record[field], str) or not record[field].strip():
                raise ValueError("exact target and scope are required")
        approval = record["approval"]
        if (not isinstance(approval, dict)
                or set(approval) != {"status", "actor", "source"}
                or approval["status"] != "approved" or approval["actor"] != owner):
            raise ValueError("scope needs an explicit owner decision")
        self.checked(approval["source"])
        # Structure and digest checks do not authenticate the human or permit a test.
        return record

    def parse(self, data):
        text = data.decode("utf-8")
        if text.count(MARKER) != 1 or not text.endswith(END):
            raise ValueError("missing or ambiguous Handoff")
        body, metadata = text.split(MARKER)
        return body.encode("utf-8"), json.loads(metadata[:-len(END)])

    def load(self, ref, *, verified=True, graph=None):
        _, handoff = self.parse(self.checked(ref))
        self.shape(handoff)
        base = output_directory(handoff["app_id"], handoff["assessment_run_id"],
                                handoff["stage"], handoff["revision"],
                                handoff["finding_id"])
        index = STAGES.index(handoff["stage"])
        primary = f"{base}/{PRIMARY[index]}"
        if ref["path"] != primary:
            raise ValueError("reference is not a canonical primary output")
        self.scope(handoff["app_id"], handoff["assessment_run_id"],
                   handoff["mode"], handoff["scope_ref"])
        self.metadata(handoff)
        if verified and handoff["verification"]["status"] != "verified":
            raise ValueError("required delivery is not verified")
        files = handoff["artifacts"]
        if not isinstance(files, dict) or not 2 <= len(files) <= 64:
            raise ValueError("invalid artifact set")
        if PRIMARY[index] not in files or "summary.md" not in files:
            raise ValueError("required output or summary missing")
        for name, checksum in files.items():
            self.filename(index, name)
            reference({"path": f"{base}/{name}", "sha256": checksum})
            raw = self.read(f"{base}/{name}")
            if name in {PRIMARY[index], "summary.md"}:
                content, duplicate = self.parse(raw)
                if duplicate != handoff:
                    raise ValueError("output and summary Handoffs differ")
            else:
                content = raw
            if digest(content) != checksum:
                raise ValueError("delivery content changed")
        graph = {} if graph is None else graph
        key = (handoff["stage"], handoff["finding_id"])
        if key in graph:
            if graph[key] != ref:
                raise ValueError("inconsistent dependency revision")
            return handoff
        graph[key] = ref
        self.inputs(handoff, graph)
        return handoff

    def shape(self, handoff):
        required = {"schema_version", "app_id", "assessment_run_id", "stage",
                    "revision", "finding_id", "mode", "scope_ref", "inputs",
                    "verification", "acceptance", "decision_refs", "limits",
                    "next_stage", "blocker", "artifacts"}
        if (not isinstance(handoff, dict) or set(handoff) != required
                or type(handoff["schema_version"]) is not int
                or handoff["schema_version"] != 2):
            raise ValueError("invalid Handoff schema")

    def metadata(self, handoff, planned=None):
        verification = handoff["verification"]
        if (not isinstance(verification, dict) or set(verification) != {"status", "checks"}
                or not isinstance(verification["status"], str)
                or verification["status"] not in {"pending", "verified", "failed", "blocked"}
                or not isinstance(verification["checks"], list)
                or len(verification["checks"]) > 16):
            raise ValueError("invalid verification record")
        if verification["status"] == "verified" and not verification["checks"]:
            raise ValueError("verification requires explicit checks")
        for check in verification["checks"]:
            if (not isinstance(check, dict) or set(check) != {"name", "result", "evidence"}
                    or not isinstance(check["name"], str) or not check["name"].strip()
                    or not isinstance(check["result"], str)
                    or check["result"] not in {"passed", "failed", "not-tested"}):
                raise ValueError("invalid check")
            ref = reference(check["evidence"])
            if planned is not None and ref["path"] in planned:
                if digest(planned[ref["path"]]) != ref["sha256"]:
                    raise ValueError("check evidence digest mismatch")
            else:
                self.checked(ref)
            if verification["status"] == "verified" and check["result"] != "passed":
                raise ValueError("failed or untested check cannot verify delivery")
        if handoff["acceptance"] != "pending":
            raise ValueError("artifact acceptance starts pending; decisions stay external")
        if not isinstance(handoff["decision_refs"], list) or len(handoff["decision_refs"]) > 16:
            raise ValueError("invalid decision references")
        for ref in handoff["decision_refs"]:
            self.checked(ref)
        for name in ("limits", "next_stage", "blocker"):
            if not isinstance(handoff[name], str) or len(handoff[name]) > 2048:
                raise ValueError("invalid handoff text")

    def inputs(self, handoff, graph):
        index = STAGES.index(handoff["stage"])
        inputs = handoff["inputs"]
        if not isinstance(inputs, list) or len(inputs) > MAX_INPUTS:
            raise ValueError("too many input references")
        seen = set()
        seen_refs = set()
        original = None
        for item in inputs:
            if not isinstance(item, dict) or set(item) != {"role", "reference", "decision"}:
                raise ValueError("invalid input")
            role = item["role"]
            if not isinstance(role, str) or role not in ROLES[index]:
                raise ValueError("unexpected input role")
            if role in seen and role != "accepted-recheck":
                raise ValueError("duplicate input role")
            seen.add(role)
            ref = reference(item["reference"])
            if ref["path"] in seen_refs:
                raise ValueError("duplicate input artifact")
            seen_refs.add(ref["path"])
            parts = ref["path"].split("/")
            if parts[:2] != ["pipeline", STAGES[ROLES[index][role]]]:
                raise ValueError("input role refers to wrong stage")
            if role == "original":
                original = ref
                suffix = f"/evidence/{handoff['finding_id']}-original.md"
                if not ref["path"].endswith(suffix):
                    raise ValueError("wrong original finding snapshot")
                discovery_path = ref["path"][:-len(suffix)] + "/brief.md"
                discovery_ref = {"path": discovery_path,
                                 "sha256": digest(self.read(discovery_path))}
                dependency = self.load(discovery_ref, graph=graph)
                if f"evidence/{handoff['finding_id']}-original.md" not in dependency["artifacts"]:
                    raise ValueError("original not in confirmed discovery set")
                self.checked(ref)
            else:
                dependency = self.load(ref, graph=graph)
            if STAGES.index(dependency["stage"]) != ROLES[index][role]:
                raise ValueError("input role refers to wrong stage")
            for field in ("app_id", "assessment_run_id", "mode", "scope_ref"):
                if dependency[field] != handoff[field]:
                    raise ValueError("cross-app/run/scope input")
            if 2 <= ROLES[index][role] <= 6 and index != 7:
                if dependency["finding_id"] != handoff["finding_id"]:
                    raise ValueError("cross-finding input")
            if role in {"accepted-recheck", "patch"} and index in {6, 7}:
                self.decision(item["decision"], ref,
                              "acceptance" if index == 7 else "human-merge")
            elif item["decision"] is not None:
                raise ValueError("unexpected input decision")
        if seen != set(ROLES[index]):
            raise ValueError("missing required input roles")
        if index in {2, 4, 6} and original is None:
            raise ValueError("original snapshot is required")

    def decision(self, decision_ref, artifact_ref, kind):
        reference(decision_ref)
        if not decision_ref["path"].startswith("knowledge/decisions/"):
            raise ValueError("human decision must stay in knowledge")
        decision = json.loads(self.checked(decision_ref))
        required = {"kind", "status", "actor", "date", "source", "artifacts"}
        if (not isinstance(decision, dict) or set(decision) != required
                or decision["kind"] != kind or decision["status"] != "accepted"
                or not isinstance(decision["date"], str)
                or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", decision["date"])):
            raise ValueError("missing exact human decision")
        source = reference(decision["source"])
        self.checked(source)
        artifact = self.load(artifact_ref)
        scope = self.scope(artifact["app_id"], artifact["assessment_run_id"],
                           artifact["mode"], artifact["scope_ref"])
        if decision["actor"] != scope["owner"]:
            raise ValueError("decision actor does not match owner")
        base = artifact_ref["path"].rsplit("/", 1)[0]
        expected = {f"{base}/{name}": digest(self.read(f"{base}/{name}"))
                    for name in artifact["artifacts"]}
        entries = decision["artifacts"]
        if not isinstance(entries, list) or len(entries) > 64:
            raise ValueError("invalid decision artifact set")
        actual = {}
        for entry in entries:
            self.checked(entry)
            if entry["path"] in actual:
                raise ValueError("duplicate decision artifact")
            actual[entry["path"]] = entry["sha256"]
        if expected != actual:
            raise ValueError("decision does not bind exact delivery")

    def filename(self, index, name):
        relative_path(name)
        allowed = name in {PRIMARY[index], "summary.md"}
        if re.fullmatch(r"evidence/[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name):
            allowed = True
        if index == 4 and name.startswith("fixtures/") and len(name.split("/")) == 2:
            allowed = True
        if not allowed:
            raise ValueError("file is outside this delivery's output contract")

    def binding(self, handoff):
        if handoff["stage"] != "00_discover":
            return
        app, run = handoff["app_id"], handoff["assessment_run_id"]
        root = "pipeline/00_discover/output"
        try:
            with self.directory(root) as directory:
                apps = []
                for name in os.listdir(directory):
                    info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                    if stat.S_ISLNK(info.st_mode):
                        raise OSError("refusing symbolic-link application output")
                    if stat.S_ISDIR(info.st_mode):
                        apps.append(name)
        except FileNotFoundError:
            # A missing output root is normal only before the first discovery.
            if (self.root / root).exists():
                raise
            apps = []
        for other in apps:
            if other == app:
                continue
            with self.directory(f"{root}/{other}") as directory:
                if run in os.listdir(directory):
                    raise ValueError("assessment run is already bound to another app")
        initial = f"{root}/{app}/{run}/r0001/brief.md"
        if handoff["revision"] != "r0001":
            previous = self.load({"path": initial, "sha256": digest(self.read(initial))},
                                 verified=False)
            if any(previous[field] != handoff[field] for field in ("mode", "scope_ref")):
                raise ValueError("assessment binding cannot change")

    def write(self, handoff, files):
        if not isinstance(handoff, dict) or not isinstance(files, dict):
            raise ValueError("handoff and files must be objects")
        if "artifacts" in handoff:
            raise ValueError("artifact hashes are computed, not supplied")
        handoff = {**handoff, "artifacts": {}}
        self.shape(handoff)
        base = output_directory(handoff["app_id"], handoff["assessment_run_id"],
                                handoff["stage"], handoff["revision"],
                                handoff["finding_id"])
        index = STAGES.index(handoff["stage"])
        if not 2 <= len(files) <= 64 or not {PRIMARY[index], "summary.md"} <= set(files):
            raise ValueError("required output and summary missing")
        self.scope(handoff["app_id"], handoff["assessment_run_id"],
                   handoff["mode"], handoff["scope_ref"])
        encoded = {}
        for name, body in files.items():
            self.filename(index, name)
            relative_path(f"{base}/{name}")
            if any(len(part) > 255 for part in name.split("/")):
                raise ValueError("artifact filename component exceeds limit")
            if not isinstance(body, str) or MARKER in body:
                raise ValueError("files must be text without embedded Handoff")
            raw = body.encode("utf-8")
            if len(raw) > MAX_FILE:
                raise ValueError("file exceeds size limit")
            handoff["artifacts"][name] = digest(raw)
            encoded[name] = raw
        planned = {f"{base}/{name}": raw for name, raw in encoded.items()
                   if name not in {PRIMARY[index], "summary.md"}}
        self.metadata(handoff, planned)
        self.inputs(handoff, {})
        block = (MARKER + json.dumps(handoff, sort_keys=True, ensure_ascii=True) + END).encode()
        for name in (PRIMARY[index], "summary.md"):
            encoded[name] += block
        if any(len(raw) > MAX_FILE for raw in encoded.values()):
            raise ValueError("encoded artifact exceeds size limit")
        parent, _, revision = base.rpartition("/")
        with self.directory("pipeline/00_discover/output", create=True) as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                self.binding(handoff)
                with self.directory(parent, create=True) as directory:
                    # An interrupted reservation stays incomplete; never reuse it.
                    os.mkdir(revision, 0o700, dir_fd=directory)
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
        primary = PRIMARY[index]
        for name in [name for name in encoded if name != primary] + [primary]:
            path = f"{base}/{name}"
            folder, _, leaf = path.rpartition("/")
            with self.directory(folder, create=True) as directory:
                fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                             os.O_NOFOLLOW, 0o600, dir_fd=directory)
                try:
                    if os.write(fd, encoded[name]) != len(encoded[name]):
                        raise OSError("incomplete artifact write")
                    os.fsync(fd)
                finally:
                    os.close(fd)
        result = {"path": f"{base}/{primary}", "sha256": digest(encoded[primary])}
        self.load(result, verified=False)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("write", "validate"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        raw = sys.stdin.read(MAX_FILE + 1)
        if len(raw.encode("utf-8")) > MAX_FILE:
            raise ValueError("input exceeds limit")
        data = json.loads(raw)
        store = OutputStore(args.root)
        if args.action == "write":
            if not isinstance(data, dict) or set(data) != {"handoff", "files"}:
                raise ValueError("write input needs handoff and files")
            result = store.write(data["handoff"], data["files"])
        else:
            store.load(data)
            result = {"status": "verified-metadata", "reference": data}
        print(json.dumps(result))
        return 0
    except (OSError, ValueError, UnicodeError, KeyError, TypeError) as error:
        print(f"Stage output failed ({type(error).__name__}); stop and inspect locally.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
