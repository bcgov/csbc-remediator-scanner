"""Command line for the toolbox: `python3 -m tools.toolbox run <tool> ...`.

--dry-run validates everything, prints the argv and the docker argv, and
exits 0 without running anything. Without --dry-run the command refuses
unless the image gate passes. Exit codes: 0 done, 2 refused.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os
import shutil
import sys

from . import evidence
from .argv import build_argv, default_values
from .catalog import DEFAULT_CATALOG, load_catalog
from .egress_oc import require_oc_tunnel, valid_oc_tunnel
from .egress import require_egress_control, require_lab_mode, valid_lab_container
from .errors import GateError, RunnerError, ToolboxError, clean_text, safe_message
from .gate import DEFAULT_DECISIONS, check_image_gate, check_parser_gate
from .parsers import parse_or_unavailable
from .ledger import DEFAULT_LEDGER, check_unused, consume
from .runner import (build_plan, default_runner, execute_plan, isolated, new_private_out_dir,
                     prepare_out_dir, read_output_file, remove_out_dir, require_phase1)
from .scope import authorize, parse_approval, read_approval, utc_now

DRY_RUN_OUT_DIR = "/tmp/csbc-toolbox-dry-run/out"  # shown only; never created


def _parse_sets(items):
    values = {}
    for item in items or []:
        name, sep, value = item.partition("=")
        if not sep or not name or name in values:
            raise ToolboxError("--set: use name=value once for each name")
        values[name] = value
    return values


def _bundle_dir(out):
    if not isinstance(out, str) or not out:
        raise ToolboxError("--out: a directory is required")
    return os.path.abspath(out)


def _lab_mode(tool, scope, lab_container):
    """Return the lab container name for internal_lab mode, or None for a normal run."""
    if lab_container is None:
        if scope.lab_container is not None:
            raise ToolboxError("the approval names a lab container; pass --lab-container")
        if tool.egress_mode == "internal_lab":
            raise ToolboxError("this catalog entry runs only in internal_lab mode; pass --lab-container")
        return None
    if not valid_lab_container(lab_container):
        raise ToolboxError("--lab-container: use letters, digits, dash and underscore, "
                           "start with a letter or digit, at most 63 characters")
    require_lab_mode(tool, scope, lab_container)
    return lab_container


def _oc_mode(tool, scope, oc_tunnel, lab_container):
    """Return the oc-<app> name for oc_tunnel mode, or None. Exactly one of the two modes may be used."""
    if oc_tunnel is None:
        if scope.oc_tunnel is not None:
            raise ToolboxError("the approval names an OC tunnel app; pass --oc-tunnel")
        return None
    if lab_container is not None or not valid_oc_tunnel(oc_tunnel):
        raise ToolboxError("--oc-tunnel: use oc-<app>, and never together with --lab-container")
    require_oc_tunnel(tool, scope, oc_tunnel)
    return oc_tunnel


def _plan_mode(tool, lab_container, oc_tunnel):
    if oc_tunnel:
        return {"egress_mode": "oc_tunnel", "oc_tunnel": oc_tunnel}
    return {"egress_mode": "internal_lab" if lab_container else tool.egress_mode, "lab_container": lab_container}


def _dry_run(tool, scope, argv, out_dir, decisions_dir, lab_container=None, oc_tunnel=None):
    egress = {"passes": False, "message": "a real run needs a verified egress rule; "
              "nothing is checked in a dry run"}
    if lab_container is not None:
        egress = {"passes": False, "mode": "internal_lab",
                  "message": "internal_lab: the run network is internal; docker network inspect "
                             "and docker inspect run only in a real run"}
    if oc_tunnel is not None:
        egress = {"passes": False, "mode": "oc_tunnel",
                  "message": "oc_tunnel: the internal csbc-oc-tunnel network is inspected only in a real run"}
    try:
        digest = check_image_gate(tool, decisions_dir)
        gate = {"passes": True, "message": "the image is accepted"}
    except GateError as error:
        digest = None
        gate = {"passes": False, "message": safe_message(error)}
    docker_argv, reason, lab = None, None, None
    try:
        plan = build_plan(tool, scope, argv, digest=digest, out_dir=out_dir,
                          **_plan_mode(tool, lab_container, oc_tunnel))
        docker_argv = list(plan.docker_argv)
        if lab_container:
            lab = {"connect_argv": list(plan.connect_argv),
                   "disconnect_argv": list(plan.disconnect_argv),
                   "inspect_network_argv": list(plan.inspect_network_argv),
                   "inspect_lab_argv": list(plan.inspect_lab_argv)}
    except RunnerError as error:
        reason = safe_message(error)
    try:
        check_parser_gate(tool, scope)
        parser = {"passes": True, "status": tool.parser_validation}
    except GateError as error:
        parser = {"passes": False, "status": tool.parser_validation, "message": safe_message(error)}
    return {
        "dry_run": True, "tool": tool.id, "tier": tool.tier, "run_id": scope.run_id,
        "labels": scope.labels, "argv": list(argv), "docker_argv": docker_argv,
        "image_gate": gate, "egress_gate": egress, "parser_gate": parser, "lab": lab,
        "runnable": bool(gate["passes"] and parser["passes"] and docker_argv is not None),
        "note": reason or "Nothing was run.",
    }


def _run(args, runner, clock, catalog_path, decisions_dir, out, egress_check, ledger_path):
    catalog = load_catalog(catalog_path)
    tool = catalog.require(args.tool)
    raw_approval, approval_sha = read_approval(args.approval)
    scope = parse_approval(raw_approval)
    authorize(tool, scope, now=clock)
    lab_container = _lab_mode(tool, scope, args.lab_container)
    oc_tunnel = _oc_mode(tool, scope, args.oc_tunnel, lab_container)
    values = default_values(tool, scope)
    values.update(_parse_sets(args.set))
    argv = build_argv(tool, scope, values)
    bundle_dir = _bundle_dir(args.out)
    if args.dry_run:
        print(json.dumps(_dry_run(tool, scope, argv, DRY_RUN_OUT_DIR, decisions_dir, lab_container, oc_tunnel),
                         indent=2,
                         sort_keys=True), file=out)
        return 0
    digest = check_image_gate(tool, decisions_dir)
    require_phase1(tool)
    check_parser_gate(tool, scope)
    network_name = f"csbc-toolbox-net-{scope.run_id}"
    if lab_container is None and oc_tunnel is None and not isolated(tool):
        require_egress_control(tool, scope, network_name, egress_check)
    # internal_lab: no iptables rule. The run network is --internal and the
    # runner proves it with read-only inspect calls (see egress.py).
    check_unused(scope.run_id, approval_sha, ledger_path)
    tool_out = new_private_out_dir() if tool.output is not None else None
    try:
        plan = build_plan(tool, scope, argv, digest=digest, out_dir=tool_out,
                          **_plan_mode(tool, lab_container, oc_tunnel))
        started = clock()
        prepare_out_dir(plan)
        errs = []  # stderr of the tool container run only
        result = execute_plan(plan, lambda *a: (r := (runner or default_runner)(*a),
                              a[0][1:2] == ["run"] and errs.append(r.stderr))[0],
                              scope=scope, digest=digest, tool=tool)
        raw = result.stdout
        if plan.out_file is not None:
            raw, cut = read_output_file(plan)
            if cut:
                result = replace(result, truncated=True)
        if result.returncode and not raw and errs: raw = clean_text(errs[-1][-500:].decode("utf-8", "replace"), 500)[0].encode()
        parsed = parse_or_unavailable(tool.parser_id, raw, plan.max_output_bytes)
        manifest = evidence.write_bundle(
            bundle_dir, tool_id=tool.id, scope=scope, plan=plan, exec_result=result,
            raw=raw, parsed=parsed, started=started, finished=clock(),
            template=tool.template)
        # Consume only after the bundle is written and verified. If the entry
        # cannot be recorded (a replay, or a ledger fault), the bundle is
        # removed and the result is refused, so a result never exists for an
        # approval that is not recorded as used.
        try:
            consume(scope.run_id, approval_sha, clock(), ledger_path)
        except BaseException:
            shutil.rmtree(bundle_dir, ignore_errors=True)
            raise
    finally:
        if tool_out:
            remove_out_dir(tool_out)
    print(json.dumps({"dry_run": False, "tool": tool.id, "run_id": scope.run_id,
                      "labels": scope.labels, "run_status": result.status,
                      "manifest": str(manifest)}, indent=2, sort_keys=True), file=out)
    return 0


def main(argv=None, *, runner=None, clock=None, catalog_path=DEFAULT_CATALOG,
         decisions_dir=DEFAULT_DECISIONS, stdout=None, stderr=None,
         egress_check=None, ledger_path=DEFAULT_LEDGER):
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    parser = argparse.ArgumentParser(prog="toolbox", description="CSBC Remediator Scanner security toolbox.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="validate and run one catalog tool")
    run.add_argument("tool")
    run.add_argument("--approval", required=True)
    run.add_argument("--out", required=True)
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--lab-container", default=None, metavar="NAME",
                     help="internal_lab mode: the one labelled synthetic lab container to attach "
                          "to the internal run network (must equal the approval lab_container)")
    run.add_argument("--oc-tunnel", default=None, metavar="NAME",
                     help="oc_tunnel mode: oc-<app>, a passive scan through the owner-made "
                          "csbc-oc-tunnel network (must equal the approval oc_tunnel)")
    run.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                     help="a typed value for a placeholder (validated)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_:
        return 2 if exit_.code else 0
    try:
        return _run(args, runner, clock or utc_now, catalog_path, decisions_dir, out,
                    egress_check, ledger_path)
    except ToolboxError as error:
        print(f"toolbox: refused: {safe_message(error)}", file=err)
        return 2
    except OSError:
        print("toolbox: refused: a file could not be read or written", file=err)
        return 2
