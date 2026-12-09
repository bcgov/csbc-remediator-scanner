"""Build the exact `docker run` argv and run it only through a runner callable.

`build_plan` is pure: it returns argv lists and runs nothing. `execute_plan`
runs the plan through an injected `runner(argv, timeout_s, max_bytes)`. The
default runner (`default_runner`) calls subprocess without a shell. Tests
never call it. The parent enforces the time limit and bounds stdout and
stderr. Tool text is never logged here.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
import re
import shutil
import stat
import subprocess
import tempfile
import threading

from .argv import build_argv, check_final_argv
from .catalog import Tool, load_catalog
from .egress import bridge_name_for, lab_network_argv, require_lab_mode, verify_lab_network
from .egress_oc import OC_GATEWAY, OC_NET, oc_host, oc_inspect_argv, require_oc_tunnel, verify_oc_network
from .egress_owned import expected_lab_labels
from .errors import DIGEST, RUN_ID, ArgvError, CatalogError, RunnerError, safe_message
from .gate import check_parser_gate
from .mounts import SourceScopeError, ro_mount_specs
from .scope import ApprovedScope
from .stderr_tail import redacted_tail

PHASE1_TOOLS = ("nmap_connect_scan", "zap_baseline", "zap_full_active", "nuclei_templates",
                "trivy_image", "trivy_fs", "semgrep_src", "gitleaks_src", "osv_scanner_src",
                "schemathesis_openapi")
OSV_DB_ENV = "OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY=/osv-db"  # offline vulnerability db mounted by mounts.py
CONTAINER_USER = "10001:10001"
STDERR_CAP = 65_536
CONTROL_CAP = 4_096
CONTROL_TIMEOUT = 30
NOT_ACCEPTED = "IMAGE_NOT_ACCEPTED"
ZAP_AUTH_ENV = "ZAP_AUTH_HEADER_VALUE"  # ZAP sends it as the Authorization header (runtime/zap_access.py)
# Sticky and write-only for others: the container user (not the owner) can create
# files but cannot list, read, rename or delete a file it did not create.
OUT_DIR_MODE = 0o1733

# Resource limits per tool. Unverified until an image is accepted and measured.
DEFAULT_RESOURCES = {"memory": "256m", "cpus": "1", "pids": "128"}
# ZAP cap (csbc-cnh.7.10): CSBC_ZAP_MEMORY, e.g. 4g; keep the -Xmx in config/tools.json near half.
ZAP_MEMORY = os.environ.get("CSBC_ZAP_MEMORY", "4g")
TOOL_RESOURCES = {
    "zap_baseline": {"memory": ZAP_MEMORY, "cpus": "1", "pids": "256"},
    "zap_full_active": {"memory": ZAP_MEMORY, "cpus": "1", "pids": "256"},
    "semgrep_src": {"memory": "2g", "cpus": "1", "pids": "256"},  # 256m was OOM-killed (exit 137)
    "osv_scanner_src": {"memory": "4g", "cpus": "1", "pids": "256"},  # the npm offline db overflows the default
    "nuclei_templates": {"memory": "1g", "cpus": "1", "pids": "256"},
    "schemathesis_openapi": {"memory": "1g", "cpus": "1", "pids": "256"},
}

FINDINGS_EXIT = {"osv_scanner_src": (1,), "gitleaks_src": (1,), "schemathesis_openapi": (1,)}  # exit 1 = findings, not a crash
_SAFE_PATH = re.compile(r"^/[A-Za-z0-9_./-]{1,300}$")
_REPO = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*(?:/[a-z0-9]+(?:[._-][a-z0-9]+)*)*$")


@dataclass(frozen=True)
class RunPlan:
    tool_id: str
    run_id: str
    argv: tuple
    image_ref: str
    image_accepted: bool
    docker_argv: tuple
    network_create_argv: tuple
    kill_argv: tuple
    rm_argv: tuple
    network_rm_argv: tuple
    network_name: str
    container_name: str
    out_dir: str | None
    out_file: str | None
    timeout_s: int
    max_output_bytes: int
    # internal_lab mode only (all None otherwise): the one lab container, the
    # alias it gets on the run network, and the exact attach, detach and
    # read-only inspect argv. See tools/toolbox/egress.py.
    lab_container: str | None = None
    lab_host: str | None = None
    connect_argv: tuple | None = None
    disconnect_argv: tuple | None = None
    inspect_network_argv: tuple | None = None
    inspect_lab_argv: tuple | None = None
    lab_labels: tuple | None = None  # (key, value) labels the lab container must carry
    oc_tunnel: str | None = None  # oc_tunnel mode only: the oc-<app> name; the network is the fixed OC_NET
    oc_inspect_argv: tuple | None = None


@dataclass(frozen=True)
class RunResult:
    returncode: int | None
    stdout: bytes
    stderr: bytes
    timed_out: bool = False


@dataclass(frozen=True)
class ExecResult:
    status: str  # completed, failed, timed_out
    returncode: int | None
    stdout: bytes
    stdout_bytes: int
    stderr_bytes: int
    truncated: bool
    timed_out: bool
    stderr_tail: str = ""


def env_flag(tool_id):
    """The one --env value a tool may carry: ZAP's login header name, or osv-scanner's offline db path."""
    if tool_id.startswith("zap"):
        return ZAP_AUTH_ENV
    if tool_id in ("nuclei_templates", "schemathesis_openapi", "semgrep_src"):
        return "HOME=/tmp"  # the run uid has no passwd entry: tools need a writable config dir
    return OSV_DB_ENV if tool_id == "osv_scanner_src" else None


def require_phase1(tool: Tool):
    if tool.id not in PHASE1_TOOLS:
        raise RunnerError("this tool is not implemented in phase 1")
    if tool.parser_status != "implemented":
        raise RunnerError("this tool has no implemented parser")


def image_repository(tool: Tool):
    upstream = tool.image_upstream or ""
    head, sep, tail = upstream.rpartition(":")
    repo = head if sep and "/" not in tail else upstream
    if not _REPO.fullmatch(repo):
        raise RunnerError("the catalog image name is not a valid repository name")
    return repo


def tmpfs_specs(tool: Tool):
    """The exact `--tmpfs` values for a tool, from the catalog list.

    Every mount is noexec and nosuid and mode 1777 (sticky, world writable), so
    the non-root container user can write it. An empty list means one /tmp.
    """
    entries = tool.tmpfs or (("/tmp", 16),)
    return tuple(f"{path}:rw,noexec,nosuid,size={size}m,mode=1777" for path, size in entries)


def build_plan(tool: Tool, scope: ApprovedScope, argv, *, digest=None, out_dir=None,
               egress_mode="internal", lab_container=None, oc_tunnel=None):
    """Return a RunPlan. Pure: no process, no file, no network.

    The run network is --internal only in lab mode (no route out at all). A real-target
    run keeps Docker's normal NAT egress; the owner's firewall rule is what restricts it
    (see `_network_create_argv`). With egress_mode internal_lab and a lab container name,
    the plan also holds the attach, detach and inspect argv for that one lab container.
    """
    require_phase1(tool)
    if egress_mode not in ("internal", "internal_lab", "oc_tunnel"):
        raise RunnerError("the egress mode is invalid")
    if (egress_mode == "oc_tunnel") != (oc_tunnel is not None) or (oc_tunnel and lab_container):
        raise RunnerError("oc_tunnel needs an app name, and only oc_tunnel takes one")
    if (egress_mode == "internal_lab") != (lab_container is not None):
        raise RunnerError("internal_lab needs a lab container name, and only internal_lab takes one")
    lab_host = require_lab_mode(tool, scope, lab_container) if lab_container is not None else None
    oc = oc_tunnel is not None
    if oc:
        require_oc_tunnel(tool, scope, oc_tunnel)
    argv = tuple(argv)
    repo = image_repository(tool)
    accepted = digest is not None
    if accepted and not DIGEST.fullmatch(digest):
        raise RunnerError("the image digest is invalid")
    image_ref = f"{repo}@{digest}" if accepted else f"{repo}@{NOT_ACCEPTED}"
    needs_out = tool.output is not None
    if needs_out:
        if not isinstance(out_dir, str) or not _SAFE_PATH.fullmatch(out_dir) \
                or ".." in out_dir.split("/"):
            raise RunnerError("the output directory must be a plain absolute path")
    elif out_dir is not None and not isinstance(out_dir, str):
        raise RunnerError("the output directory is invalid")
    name = f"csbc-toolbox-{scope.run_id}"
    network = OC_NET if oc else f"csbc-toolbox-net-{scope.run_id}"  # the OC network is owner-made
    resources = TOOL_RESOURCES.get(tool.id, DEFAULT_RESOURCES)
    label = f"csbc.toolbox.run={scope.run_id}"
    docker = ["docker", "run", "--rm", "--pull", "never", "--name", name,
              "--network", network, "--read-only", "--user", tool.container_user,
              "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
              "--pids-limit", resources["pids"], "--memory", resources["memory"],
              "--memory-swap", resources["memory"], "--cpus", resources["cpus"],
              ]
    if oc:
        docker += ["--add-host", f"{oc_host(oc_tunnel)}:{OC_GATEWAY}"]
    for spec in tmpfs_specs(tool):
        docker += ["--tmpfs", spec]
    if needs_out:
        docker += ["--mount", f"type=bind,source={out_dir},target={tool.output[0]}"]
    try:
        ro_specs = ro_mount_specs(tool.id, scope.identity_ref)
    except SourceScopeError as error:
        raise RunnerError(str(error)) from None
    for spec in ro_specs:
        docker += ["--mount", spec]
    if tool.workdir:
        docker += ["--workdir", tool.workdir]
    if env_flag(tool.id):  # ZAP: name only, the value (an optional login header) comes from _env()
        docker += ["--env", env_flag(tool.id)]
    docker += ["--label", label, "--entrypoint", argv[0], image_ref, *argv[1:]]
    seconds = min(tool.limits["max_seconds"], scope.limits["max_seconds"])
    cap = min(tool.limits["max_output_bytes"], scope.limits["max_output_bytes"])
    lab = lab_network_argv(network, lab_container, lab_host) if lab_container else {}
    return RunPlan(
        tool_id=tool.id, run_id=scope.run_id, argv=argv, image_ref=image_ref,
        image_accepted=accepted, docker_argv=tuple(docker),
        network_create_argv=() if oc else _network_create_argv(network, label, lab_container is not None or isolated(tool)),
        kill_argv=("docker", "kill", name),
        rm_argv=("docker", "rm", "--force", name),
        network_rm_argv=() if oc else ("docker", "network", "rm", network),
        network_name=network, container_name=name,
        out_dir=out_dir if needs_out else None,
        out_file=tool.output[1] if needs_out else None, timeout_s=seconds, max_output_bytes=cap,
        lab_container=lab_container, lab_host=lab_host,
        connect_argv=lab.get("connect"), disconnect_argv=lab.get("disconnect"),
        inspect_network_argv=lab.get("inspect_network"), inspect_lab_argv=lab.get("inspect_lab"),
        lab_labels=expected_lab_labels(scope, lab_container) if lab_container else None,
        oc_tunnel=oc_tunnel, oc_inspect_argv=oc_inspect_argv() if oc else None)


_NO_VALUE_FLAGS = frozenset({"--rm", "--read-only"})
_VALUE_FLAGS = frozenset({
    "--pull", "--name", "--network", "--user", "--cap-drop", "--security-opt",
    "--pids-limit", "--memory", "--memory-swap", "--cpus", "--tmpfs", "--mount",
    "--label", "--entrypoint", "--workdir", "--add-host", "--env"})
_REQUIRED_FLAGS = ("--rm", "--read-only", "--pull", "--name", "--network", "--user",
                   "--cap-drop", "--security-opt", "--pids-limit", "--memory",
                   "--memory-swap", "--cpus", "--label", "--entrypoint")
_COUNT = re.compile(r"^[1-9][0-9]{0,5}$")
_MEMORY = re.compile(r"^[1-9][0-9]{0,5}[mg]$")
_CPUS = re.compile(r"^[1-9][0-9]?(?:\.[0-9]{1,2})?$")
_IMAGE_DIGEST_REF = re.compile(r"^[a-z0-9][a-z0-9._/-]{0,199}@sha256:[0-9a-f]{64}$")
MAX_TMPFS_MB = 512
_TMPFS_SPEC = re.compile(r"^(/[A-Za-z0-9_][A-Za-z0-9_./-]{0,127}):rw,noexec,nosuid,size=([1-9][0-9]{0,3})m,mode=1777$")


def _refuse_flag():
    raise RunnerError("the docker argv holds a forbidden flag")


def check_plan_is_safe(plan: RunPlan, *, scope: ApprovedScope, digest, tool=None):
    """Allowlist check of the whole plan. Refuse anything build_plan does not emit.

    No plan field is trusted. Every expected value is recomputed from the run
    id and the catalog tool (`tool`, or the shipped catalog entry for
    `plan.tool_id`). `scope` (the approval) and `digest` (the accepted image
    digest) are required. The image reference must equal the catalog
    repository plus that digest. The tool arguments are recovered from the
    plan argv by the catalog template and rebuilt with `build_argv`, so the
    template, the flag deny list, the approved target and ports and the scope
    limits are checked again. The plan limits must not exceed the approval
    limits.

    The tokens before the image are parsed as flag and value pairs. Every flag
    must be one that build_plan emits, may appear once (a tmpfs may repeat with
    distinct allowed values), and must carry the exact value the plan implies.
    The `--flag=value` form, short flags and unknown flags are refused. After
    the image the arguments must equal the plan argv.
    """
    expected = _expected(plan, tool, digest, scope)
    docker = list(plan.docker_argv)
    if docker[:2] != ["docker", "run"]:
        raise RunnerError("the docker argv must start with docker run")
    if any("docker.sock" in t for t in docker):
        raise RunnerError("the docker socket is never mounted")
    resources = TOOL_RESOURCES.get(plan.tool_id, DEFAULT_RESOURCES)
    allowed_tmpfs = set(tmpfs_specs(expected["tool"]))
    expected_user = expected["tool"].container_user
    expected_mount = None if expected["tool"].output is None else \
        f"type=bind,source={plan.out_dir},target={expected['tool'].output[0]}"
    seen = {}
    tmpfs_seen = []
    mounts = 0
    try:
        ro_expected = set(ro_mount_specs(plan.tool_id, scope.identity_ref))
    except SourceScopeError as error:
        raise RunnerError(str(error)) from None
    ro_seen = []
    index = 2
    while index < len(docker):
        token = docker[index]
        if not token.startswith("-"):
            break
        if token in _NO_VALUE_FLAGS:
            value = None
            index += 1
        elif token in _VALUE_FLAGS:
            if index + 1 >= len(docker):
                _refuse_flag()
            value = docker[index + 1]
            index += 2
        else:
            _refuse_flag()
        if token == "--mount" and value in ro_expected and value not in ro_seen:
            ro_seen.append(value)
            continue
        if token == "--mount":
            mounts += 1
            if mounts > 1 or plan.out_dir is None or value != expected_mount \
                    or not _SAFE_PATH.fullmatch(plan.out_dir) \
                    or ".." in plan.out_dir.split("/") or plan.out_dir == "/":
                raise RunnerError("only one output directory mount is allowed")
            continue
        if token == "--tmpfs":
            match = _TMPFS_SPEC.fullmatch(value or "")
            if match is None or int(match.group(2)) > MAX_TMPFS_MB \
                    or value not in allowed_tmpfs or value in tmpfs_seen:
                _refuse_flag()
            tmpfs_seen.append(value)
            continue
        if token in seen:
            raise RunnerError("the docker argv repeats a flag")
        seen[token] = value
    for flag in _REQUIRED_FLAGS:
        if flag not in seen:
            raise RunnerError("the docker argv lacks a required isolation flag")
    exact = {"--pull": "never", "--name": plan.container_name, "--cap-drop": "ALL",
             "--security-opt": "no-new-privileges", "--user": expected_user,
             "--label": f"csbc.toolbox.run={plan.run_id}",
             "--entrypoint": plan.argv[0] if plan.argv else None}
    if seen.get("--env") != env_flag(plan.tool_id):
        raise RunnerError("the docker argv has a value the plan does not allow")
    if seen.get("--workdir") != expected["tool"].workdir:
        raise RunnerError("the docker argv has a value the plan does not allow")
    for flag, wanted in exact.items():
        if seen[flag] != wanted:
            raise RunnerError("the docker argv has a value the plan does not allow")
    if seen.get("--add-host") != (f"{oc_host(plan.oc_tunnel)}:{OC_GATEWAY}" if plan.oc_tunnel else None):
        raise RunnerError("the docker argv has a host entry the plan does not allow")
    if seen["--network"] != plan.network_name:
        if seen["--network"] in ("host", "none", "bridge") \
                or seen["--network"].startswith("container:"):
            raise RunnerError("the docker argv uses the host network or a shared network")
        raise RunnerError("the docker argv names a network other than the plan network")
    if set(tmpfs_seen) != allowed_tmpfs:
        raise RunnerError("the docker argv has a tmpfs the plan does not allow")
    if seen["--pids-limit"] != resources["pids"] or seen["--memory"] != resources["memory"] \
            or seen["--memory-swap"] != resources["memory"] or seen["--cpus"] != resources["cpus"] \
            or not (_COUNT.fullmatch(seen["--pids-limit"]) and _MEMORY.fullmatch(seen["--memory"])
                    and _CPUS.fullmatch(seen["--cpus"])):
        raise RunnerError("the docker argv has a resource limit the plan does not allow")
    if set(ro_seen) != ro_expected:
        raise RunnerError("the docker argv lacks a read-only mount the plan needs")
    if (plan.out_dir is not None) != (mounts == 1):
        raise RunnerError("only one output directory mount is allowed")
    if index >= len(docker) or docker[index] != plan.image_ref:
        raise RunnerError("the docker argv does not name the plan image at the expected place")
    if plan.image_accepted and not _IMAGE_DIGEST_REF.fullmatch(plan.image_ref):
        raise RunnerError("the image must be named by digest")
    if docker[index + 1:] != list(plan.argv[1:]):
        raise RunnerError("the docker argv tool arguments differ from the plan")
    _check_network_create(plan, expected)
    return plan


_FORBIDDEN_OUT = frozenset({"/", "/home", "/root", "/var", "/etc", "/proc", "/sys", "/tmp",
                            "/usr", "/bin", "/boot", "/dev", "/run", "/opt", "/mnt"})
_TOOL_PARENT = re.compile(r"^csbc-toolbox-[A-Za-z0-9_]{1,32}$")
# Parents made by new_private_out_dir in this process. A plan out_dir must be
# the child of one of them: the tool made it, the plan did not choose it.
_CREATED_PARENTS = set()


def _check_out_dir(out_dir):
    if not isinstance(out_dir, str) or not _SAFE_PATH.fullmatch(out_dir) \
            or ".." in out_dir.split("/") or out_dir in _FORBIDDEN_OUT:
        raise RunnerError("the output directory is not allowed")
    parent, base = os.path.split(out_dir)
    if base != "out" or parent in _FORBIDDEN_OUT or not _TOOL_PARENT.fullmatch(os.path.basename(parent)) \
            or os.path.dirname(parent) != os.path.realpath(tempfile.gettempdir()) \
            or parent not in _CREATED_PARENTS:
        raise RunnerError("the output directory was not made by the toolbox")


_SPLIT = re.compile(r"\{([^{}]*)\}")


def _recover_values(template, argv):
    """Read the placeholder values back from argv by the catalog template."""
    if len(argv) != len(template):
        raise RunnerError("the plan arguments do not fit the catalog template")
    values = {}
    for fixed, token in zip(template, argv):
        parts = _SPLIT.split(fixed)
        if len(parts) == 1:
            if token != fixed:
                raise RunnerError("the plan arguments change a fixed template token")
            continue
        names = parts[1::2]
        pattern = "".join(re.escape(part) if i % 2 == 0 else "(.+?)"
                          for i, part in enumerate(parts))
        match = re.fullmatch(pattern, token, re.DOTALL)
        if match is None:
            raise RunnerError("the plan arguments do not fit the catalog template")
        for name, value in zip(names, match.groups()):
            if values.setdefault(name, value) != value:
                raise RunnerError("the plan arguments repeat a value with a different text")
    return values


def _check_arguments(plan, tool, scope):
    values = _recover_values(tool.template, plan.argv)
    try:
        check_final_argv(tool, plan.argv)
        rebuilt = build_argv(tool, scope, values)
    except ArgvError as error:
        raise RunnerError("the plan tool arguments are refused: " + safe_message(error)) from None
    if tuple(rebuilt) != plan.argv:
        raise RunnerError("the plan tool arguments differ from the rebuilt arguments")


def _expected(plan, tool, digest, scope):
    """Recompute every plan value that is not free text. Raise on any difference."""
    if not isinstance(scope, ApprovedScope):
        raise RunnerError("the approval is required to check a plan")
    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise RunnerError("the accepted image digest is required to check a plan")
    if not isinstance(plan.run_id, str) or not RUN_ID.fullmatch(plan.run_id):
        raise RunnerError("the plan run id is invalid")
    if tool is None:
        try:
            tool = load_catalog().get(plan.tool_id)
        except CatalogError:
            raise RunnerError("the plan tool is not in the catalog") from None
    if tool.id != plan.tool_id:
        raise RunnerError("the plan tool is not the catalog tool")
    if scope.run_id != plan.run_id or scope.tool != tool.id:
        raise RunnerError("the approval is not the approval of this plan")
    require_phase1(tool)
    run = plan.run_id
    name, network = f"csbc-toolbox-{run}", f"csbc-toolbox-net-{run}"
    if plan.oc_tunnel is not None:
        network = OC_NET
    if plan.container_name != name or plan.network_name != network:
        raise RunnerError("the plan names differ from the run id")
    if not isinstance(plan.argv, tuple) or not plan.argv \
            or not all(isinstance(t, str) for t in plan.argv) \
            or plan.argv[0] != tool.template[0]:
        raise RunnerError("the plan entrypoint is not the catalog entrypoint")
    repo = image_repository(tool)
    if not isinstance(plan.image_accepted, bool):
        raise RunnerError("the plan image state is invalid")
    if plan.image_accepted:
        if plan.image_ref != f"{repo}@{digest}":
            raise RunnerError("the plan image is not the catalog image")
    elif plan.image_ref != f"{repo}@{NOT_ACCEPTED}":
        raise RunnerError("the plan image is not the catalog image")
    if plan.kill_argv != ("docker", "kill", name) \
            or plan.rm_argv != ("docker", "rm", "--force", name) \
            or plan.network_rm_argv != (() if plan.oc_tunnel else ("docker", "network", "rm", network)):
        raise RunnerError("the cleanup argv differs from the expected argv")
    for value, limit in ((plan.timeout_s, min(tool.limits["max_seconds"],
                                               scope.limits["max_seconds"])),
                         (plan.max_output_bytes, min(tool.limits["max_output_bytes"],
                                                     scope.limits["max_output_bytes"]))):
        if type(value) is not int or not 1 <= value <= limit:
            raise RunnerError("the plan limit is outside the approval limit")
    check_parser_gate(tool, scope)
    lab = _expected_lab(plan, tool, scope, network)
    _expected_oc(plan, tool, scope)
    if plan.out_file != (tool.output[1] if tool.output is not None else None):
        raise RunnerError("the plan output file differs from the catalog")
    _check_arguments(plan, tool, scope)
    if tool.output is not None:
        _check_out_dir(plan.out_dir)
    elif plan.out_dir is not None:
        raise RunnerError("the plan has an output directory the tool does not use")
    return {"name": name, "network": network, "tool": tool}


def _expected_oc(plan, tool, scope):
    if plan.oc_tunnel is None:
        if plan.oc_inspect_argv is not None or scope.oc_tunnel is not None:
            raise RunnerError("the plan and the approval disagree about the OC tunnel")
        return
    if plan.lab_container is not None:
        raise RunnerError("the plan mixes lab and OC tunnel modes")
    require_oc_tunnel(tool, scope, plan.oc_tunnel)
    if plan.oc_inspect_argv != oc_inspect_argv():
        raise RunnerError("the OC inspect argv differs from the expected argv")


def _expected_lab(plan, tool, scope, network):
    """Check the internal_lab fields of a plan against the approval. Return the lab argv."""
    fields = (plan.lab_container, plan.lab_host, plan.connect_argv, plan.disconnect_argv,
              plan.inspect_network_argv, plan.inspect_lab_argv)
    if plan.lab_container is None:
        if any(f is not None for f in fields):
            raise RunnerError("the plan holds lab fields without a lab container")
        if tool.egress_mode == "internal_lab":
            raise RunnerError("this catalog entry runs only in internal_lab mode")
        return None
    host = require_lab_mode(tool, scope, plan.lab_container)
    argv = lab_network_argv(network, plan.lab_container, host)
    if plan.lab_host != host or plan.connect_argv != argv["connect"] \
            or plan.disconnect_argv != argv["disconnect"] \
            or plan.inspect_network_argv != argv["inspect_network"] \
            or plan.inspect_lab_argv != argv["inspect_lab"] \
            or plan.lab_labels != expected_lab_labels(scope, plan.lab_container):
        raise RunnerError("the lab attach argv differs from the expected argv")
    return argv


def _network_create_argv(network, label, lab):
    """Lab mode: the run network is --internal (no route out at all; proven by
    `check_lab_network`). Real-target mode: the network keeps Docker's normal NAT egress
    to every address, exactly as `egress.py` assumes ("A container network made by Docker
    has NAT egress to every address") -- it is the owner's DOCKER-USER firewall rule,
    verified read-only by `require_egress_control`, that is meant to restrict it, not the
    network itself. An --internal network here would make every real run unreachable
    regardless of any firewall rule. Containers of one run may talk to each other only in
    lab mode, where the egress check proves that exactly the tool and the one labelled lab
    container are attached. In every other mode they may not."""
    argv = ["docker", "network", "create", "--driver", "bridge"]
    if lab:
        argv += ["--internal"]
    else:
        argv += ["--opt", "com.docker.network.bridge.enable_icc=false"]
    argv += ["--opt", f"com.docker.network.bridge.name={bridge_name_for(network)}",
             "--label", label, network]
    return tuple(argv)

def isolated(tool):
    """Source and image tools: no egress rule and no tunnel, so they get an --internal network (no route out)."""
    return tool.egress_rule_id is None and not tool.oc_tunnel


def _check_network_create(plan: RunPlan, expected_values):
    label = f"csbc.toolbox.run={plan.run_id}"
    expected = [] if plan.oc_tunnel else list(_network_create_argv(
        expected_values["network"], label, plan.lab_container is not None or isolated(expected_values["tool"])))
    if list(plan.network_create_argv) != expected:
        raise RunnerError("the network create argv differs from the plan")


def new_private_out_dir():
    """Create a fresh private parent (mkdtemp, mode 0700). Return the child path to use.

    The child directory does not exist yet. `prepare_out_dir` creates it.
    The path is not derived from any path the caller gave.
    """
    parent = os.path.realpath(tempfile.mkdtemp(prefix="csbc-toolbox-"))
    _CREATED_PARENTS.add(parent)
    return os.path.join(parent, "out")


def remove_out_dir(out_dir):
    """Remove an output directory made by new_private_out_dir, with its parent."""
    parent = os.path.dirname(out_dir)
    _CREATED_PARENTS.discard(parent)
    if os.path.basename(parent).startswith("csbc-toolbox-") and not os.path.islink(parent):
        shutil.rmtree(parent, ignore_errors=True)


def prepare_out_dir(plan: RunPlan):
    """Create the write-only output directory. Only for a real run.

    The parent must be a real directory owned by the current user with no group
    or other access. The directory is made with os.mkdir (it must not exist) and
    its mode is set through a file descriptor opened with O_NOFOLLOW, so a
    symlink is never followed.
    """
    if plan.out_dir is None:
        return
    parent = os.path.dirname(plan.out_dir)
    try:
        info = os.lstat(parent)
    except OSError:
        raise RunnerError("the output parent directory is not usable") from None
    if not stat.S_ISDIR(info.st_mode) \
            or (hasattr(os, "getuid") and info.st_uid != os.getuid()) \
            or stat.S_IMODE(info.st_mode) & 0o077:
        raise RunnerError("the output parent directory must be a private directory of this user")
    try:
        os.mkdir(plan.out_dir, 0o700)
        fd = os.open(plan.out_dir, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                     | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        raise RunnerError("the output directory cannot be created") from None
    try:
        if not stat.S_ISDIR(os.fstat(fd).st_mode):
            raise RunnerError("the output directory cannot be created")
        os.fchmod(fd, OUT_DIR_MODE)
    except OSError:
        raise RunnerError("the output directory mode cannot be set") from None
    finally:
        os.close(fd)


def read_output_file(plan: RunPlan):
    """Read the tool output file under the cap. Return (bytes, truncated)."""
    if plan.out_dir is None or plan.out_file is None:
        return b"", False
    path = os.path.join(plan.out_dir, plan.out_file)
    try:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode):
            raise RunnerError("the output file is not a regular file")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        return b"", False
    except OSError:
        raise RunnerError("the output file cannot be read") from None
    with os.fdopen(fd, "rb") as handle:
        data = handle.read(plan.max_output_bytes + 1)
    return data[:plan.max_output_bytes], len(data) > plan.max_output_bytes


def _env():
    keep = {"PATH": "/usr/local/bin:/usr/bin:/bin"}
    for key in ("HOME", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT", ZAP_AUTH_ENV):
        if os.environ.get(key):
            keep[key] = os.environ[key]
    return keep


def default_runner(argv, timeout_s, max_bytes):
    """Run argv without a shell. Bound stdout and stderr. Kill on timeout.

    Tests never call this function with a real argv.
    """
    process = subprocess.Popen(list(argv), shell=False, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               close_fds=True, env=_env())
    buffers = {"out": bytearray(), "err": bytearray()}

    def pump(stream, key, cap):
        while True:
            chunk = stream.read(65_536)
            if not chunk:
                break
            room = cap + 1 - len(buffers[key])
            if room > 0:
                buffers[key] += chunk[:room]

    threads = [threading.Thread(target=pump, args=(process.stdout, "out", max_bytes), daemon=True),
               threading.Thread(target=pump, args=(process.stderr, "err", STDERR_CAP), daemon=True)]
    for thread in threads:
        thread.start()
    timed_out = False
    try:
        process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.kill()
        process.wait()
    for thread in threads:
        thread.join(5)
    return RunResult(process.returncode, bytes(buffers["out"]), bytes(buffers["err"]), timed_out)


def execute_plan(plan: RunPlan, runner, *, scope: ApprovedScope, digest, tool=None):
    """Run the plan through `runner`. Always clean up. Return an ExecResult.

    The approval (`scope`) and the accepted digest are required; the plan is
    checked against them before anything runs.
    """
    check_plan_is_safe(plan, scope=scope, digest=digest, tool=tool)
    if not plan.image_accepted:
        raise RunnerError("the image is not accepted; nothing runs")
    if not callable(runner):
        raise RunnerError("a runner callable is required")
    oc = plan.oc_tunnel is not None
    if oc:
        verify_oc_network(runner, plan)  # the owner-made network, before and after; never created here
    else:
        created = runner(list(plan.network_create_argv), CONTROL_TIMEOUT, CONTROL_CAP)
        if created.returncode != 0:
            raise RunnerError("the network could not be created")
    lab = plan.lab_container is not None
    attach_tried = False
    try:
        if lab:
            # internal_lab: attach the one lab container, then prove (read-only)
            # that the network is internal and holds only that container.
            attach_tried = True
            attached = runner(list(plan.connect_argv), CONTROL_TIMEOUT, CONTROL_CAP)
            if attached.returncode != 0:
                raise RunnerError("the lab container could not be attached to the run network")
            verify_lab_network(runner, plan, tool_attached=False)
        result = runner(list(plan.docker_argv), plan.timeout_s, plan.max_output_bytes)
        if result.timed_out:
            _quiet(runner, plan.kill_argv)
        if lab:
            # After the run only the lab container may remain on the network.
            verify_lab_network(runner, plan, tool_attached=False)
        if oc:
            verify_oc_network(runner, plan)
    finally:
        # Order: remove the tool container, detach the lab container, then
        # remove the network. A network with an attached container cannot be removed.
        _quiet(runner, plan.rm_argv)
        if attach_tried:
            _quiet(runner, plan.disconnect_argv)
        if not oc:
            _quiet(runner, plan.network_rm_argv)
    stdout = bytes(result.stdout)
    truncated = len(stdout) > plan.max_output_bytes
    stdout = stdout[:plan.max_output_bytes]
    stderr_len = len(result.stderr)
    status = "timed_out" if result.timed_out else (
        "completed" if result.returncode in (0, *FINDINGS_EXIT.get(plan.tool_id, ())) else "failed")
    return ExecResult(status=status, returncode=result.returncode, stdout=stdout,
                      stdout_bytes=len(stdout), stderr_bytes=min(stderr_len, STDERR_CAP),
                      truncated=truncated or stderr_len > STDERR_CAP,
                      timed_out=result.timed_out,
                      stderr_tail=redacted_tail(result.stderr or result.stdout, result.returncode, result.timed_out))  # some tools (schemathesis) print errors on stdout


def _quiet(runner, argv):
    try:
        runner(list(argv), CONTROL_TIMEOUT, CONTROL_CAP)
    except Exception:  # cleanup must not hide the first fault
        pass
