"""Fail-closed egress gate for a real run.

A container network made by Docker has NAT egress to every address. The
rule "reach only the approved target" is an owner firewall rule on the host.
Code cannot prove that the rule is correct. It can do two things:

1. Refuse a real run unless the catalog and the approval both name the same
   egress rule id (`network_policy.egress_rule_id` and `egress_rule_id`).
2. Run a read-only check that the named rule exists. The default check lists
   the DOCKER-USER chain and looks for a DROP or REJECT rule that (a) has the
   exact comment `csbc-toolbox-egress:<rule id>` and (b) names the bridge of
   this run network (`-i <bridge>`). The run network is created with a fixed
   bridge name (`bridge_name_for`), so the rule is tied to this run network.
   An ACCEPT rule is never proof of a block. The check cannot prove that the
   rule blocks every other destination: the owner must review the rule set.
   It never calls Docker. On any fault it answers false. Tests inject a fake
   check.

The default is to refuse. Unlike lab mode, the real-run network is NOT created
with `--internal`: it keeps Docker's normal NAT egress, since that egress is
exactly what the owner's firewall rule above is meant to restrict. An
`--internal` network here would make every real run unreachable regardless of
any firewall rule, defeating the point of this gate.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess

from .egress_owned import SYNTHETIC_LABEL, data_class_error, missing_label
from .errors import LAB_CONTAINER, RunnerError

CHECK_TIMEOUT_S = 10
COMMENT_PREFIX = "csbc-toolbox-egress:"


def bridge_name_for(network_name):
    """The fixed Linux bridge name of a run network (15 characters at most)."""
    return "br-" + hashlib.sha256(str(network_name).encode("utf-8")).hexdigest()[:12]


def default_egress_check(rule_id, network_name=None):
    """Return True only when a DROP or REJECT rule for this run network exists. Read-only."""
    if not isinstance(rule_id, str) or not rule_id or not isinstance(network_name, str) \
            or not network_name:
        return False
    try:
        done = subprocess.run(["sudo", "-n", "iptables", "-S", "DOCKER-USER"], shell=False,
                              stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=CHECK_TIMEOUT_S, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    if done.returncode != 0:
        return False
    comment = re.compile(r'(?:^|\s)--comment "?' + re.escape(COMMENT_PREFIX + rule_id)
                         + r'"?(?:\s|$)')
    bridge = re.compile(r"(?<!!)(?:^|\s)-i\s+" + re.escape(bridge_name_for(network_name))
                        + r"(?:\s|$)")
    action = re.compile(r"(?:^|\s)-j\s+(?:DROP|REJECT)(?:\s|$)")
    for line in done.stdout.decode("utf-8", "replace").splitlines():
        if line.startswith("-A ") and comment.search(line) and bridge.search(line) \
                and action.search(line):
            return True
    return False


def require_egress_control(tool, scope, network_name, check=None):
    """Raise RunnerError unless a verified egress control exists."""
    rule = tool.egress_rule_id
    if not rule:
        raise RunnerError(
            "egress gate: the catalog names no egress_rule_id for this tool; a real run is "
            "refused (see containers/toolbox/README.md)")
    if scope.egress_rule_id is None:
        raise RunnerError("egress gate: the approval names no egress_rule_id; a real run is refused")
    if scope.egress_rule_id != rule:
        raise RunnerError("egress gate: the approval egress rule differs from the catalog rule")
    check = check or default_egress_check
    try:
        verified = check(rule, network_name) is True
    except Exception:  # a failing check is a refusal, never a pass
        verified = False
    if not verified:
        raise RunnerError("egress gate: the egress rule could not be verified; a real run is refused")
    return rule


# ---------------------------------------------------------------- internal_lab
#
# Mode `internal_lab` is for the synthetic lab only. The run network is made
# with --internal (no route out: stronger than a DROP rule). The parent
# attaches the one labelled lab container to it. The checks below are
# read-only `docker network inspect` and `docker inspect` calls through the
# injected runner. They prove that the network has no route out and that only
# the expected containers are attached. They do NOT prove what the tool sends
# to the lab, and they never relax the iptables mode for a real target.

LAB_LABEL, LAB_LABEL_VALUE = SYNTHETIC_LABEL
LAB_HOST_SUFFIXES = (".test", ".invalid", ".localhost")
INSPECT_CAP = 65_536


def valid_lab_container(name):
    return isinstance(name, str) and LAB_CONTAINER.fullmatch(name) is not None


def lab_host_name(host):
    """True for a lab DNS name the parent can use as a network alias.

    Loopback names and addresses are lab hosts for a placeholder approval, but
    they cannot be an alias, so internal_lab refuses them.
    """
    return isinstance(host, str) and host.lower() == host and host.endswith(LAB_HOST_SUFFIXES) \
        and len(host) <= 253


def require_lab_mode(tool, scope, lab_container):
    """Raise RunnerError unless internal_lab mode is allowed. Pure: no process."""
    if not valid_lab_container(lab_container):
        raise RunnerError("internal_lab: the lab container name is invalid")
    if tool.egress_mode not in ("internal", "internal_lab"):
        raise RunnerError("internal_lab: the catalog egress mode does not allow a lab run")
    problem = data_class_error(scope)
    if problem:
        raise RunnerError(problem)
    host = scope.host if scope.url is None else scope.url["host"]
    if not lab_host_name(host):
        raise RunnerError("internal_lab: the approved host must be a lab name "
                          "(ending in .test, .invalid or .localhost)")
    if scope.lab_container is None or scope.lab_container != lab_container:
        raise RunnerError("internal_lab: the approval lab_container differs from the lab container")
    return host


def lab_network_argv(network_name, lab_container, host):
    """The exact attach, detach and inspect argv for one run. All are fixed tuples."""
    return {
        "connect": ("docker", "network", "connect", "--alias", host, network_name, lab_container),
        "disconnect": ("docker", "network", "disconnect", "--force", network_name, lab_container),
        "inspect_network": ("docker", "network", "inspect", network_name),
        "inspect_lab": ("docker", "inspect", "--type", "container", lab_container),
    }


def _json_document(result, what):
    if getattr(result, "returncode", None) != 0:
        raise RunnerError(f"internal_lab: the {what} could not be inspected")
    data = bytes(getattr(result, "stdout", b""))
    if not data or len(data) > INSPECT_CAP:
        raise RunnerError(f"internal_lab: the {what} inspect output is empty or too large")
    try:
        document = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        raise RunnerError(f"internal_lab: the {what} inspect output is not JSON") from None
    if not isinstance(document, list) or len(document) != 1 or not isinstance(document[0], dict):
        raise RunnerError(f"internal_lab: the {what} inspect output has an unexpected shape")
    return document[0]


def check_lab_network(network_result, lab_result, *, network_name, lab_container,
                      tool_container, tool_attached, labels=(SYNTHETIC_LABEL,)):
    """Fail closed unless the run network and the lab container are as required.

    The network must be named as expected and have Internal true. The attached
    containers must be exactly the lab container, plus the tool container when
    `tool_attached` is true. The lab container must be the one named (not an
    id prefix match) and carry the label csbc.lab=synthetic.
    """
    if not labels:  # an empty or missing label list would skip the label check: refuse instead
        raise RunnerError("internal_lab: no expected container labels were given; refused")
    network = _json_document(network_result, "network")
    if network.get("Name") != network_name:
        raise RunnerError("internal_lab: the inspected network is not the run network")
    if network.get("Internal") is not True:
        raise RunnerError("internal_lab: the run network is not internal; refused")
    attached = network.get("Containers")
    if attached is None:
        attached = {}
    if not isinstance(attached, dict):
        raise RunnerError("internal_lab: the network container list has an unexpected shape")
    names = []
    for entry in attached.values():
        if not isinstance(entry, dict) or not isinstance(entry.get("Name"), str):
            raise RunnerError("internal_lab: the network container list has an unexpected shape")
        names.append(entry["Name"])
    wanted = [lab_container] + ([tool_container] if tool_attached else [])
    if sorted(names) != sorted(wanted):
        raise RunnerError("internal_lab: the containers on the run network are not exactly "
                          "the expected ones; refused")
    lab = _json_document(lab_result, "lab container")
    if lab.get("Name") != "/" + lab_container:
        raise RunnerError("internal_lab: the inspected container is not the named lab container")
    config = lab.get("Config")
    absent = missing_label(config.get("Labels") if isinstance(config, dict) else None, labels)
    if absent:
        raise RunnerError(f"internal_lab: the lab container lacks the label {absent}")
    return True


def verify_lab_network(runner, plan, *, tool_attached):
    """Inspect through the injected runner (read-only) and run `check_lab_network`."""
    control_timeout = 30

    def call(argv):
        try:
            return runner(list(argv), control_timeout, INSPECT_CAP)
        except Exception:
            raise RunnerError("internal_lab: an inspect call failed; refused") from None

    return check_lab_network(
        call(plan.inspect_network_argv), call(plan.inspect_lab_argv),
        network_name=plan.network_name, lab_container=plan.lab_container,
        tool_container=plan.container_name, tool_attached=tool_attached, labels=plan.lab_labels)
