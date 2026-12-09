#!/usr/bin/env bash
# Host/environment reconnaissance. Read-only. Run before any scan or exploit.
#
# Purpose: know where the agent itself is executing before it touches a target.
# This never modifies or deletes the host facts it discovers. It only reads
# identity, privilege, and OS/kernel facts needed to (a) judge blast radius, and
# (b) look up known vulnerabilities for this exact kernel/OS/architecture.
#
# See identity/AGENTS.md, "Identity" > "Host reconnaissance" for when this must run.

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/observe.sh"
observe_script tools/recon.sh started
trap 'rc=$?; if [ "$rc" -eq 0 ]; then observe_script tools/recon.sh completed || exit 1; else observe_script tools/recon.sh failed || exit 1; fi' EXIT

echo "=== Current user ==="
whoami 2>/dev/null || echo "whoami: not available"
id 2>/dev/null || echo "id: not available"

echo
echo "=== Groups and root-escalation risk ==="
groups 2>/dev/null || echo "groups: not available"
root_risk=0
# Named groups (works when the current UID has a /etc/passwd entry).
if id -nG 2>/dev/null | grep -qE '(^| )(root|wheel|sudo|docker|admin)( |$)'; then
    root_risk=1
fi
# Numeric fallback: an arbitrary/unmapped UID (common in OpenShift containers) has
# no name to resolve, so `id -nG` can succeed while reporting nothing useful, or fail
# outright. GID 0 is root's group number regardless of whether it has a name here.
if id -G 2>/dev/null | grep -qE '(^| )0( |$)'; then
    root_risk=1
fi
if [ "$root_risk" = "1" ]; then
    echo "WARNING: current user is a member of a group that can usually reach root"
    echo "         (root/wheel/sudo/docker/admin, or numeric GID 0). Treat this"
    echo "         session as high-privilege."
fi
if command -v sudo >/dev/null 2>&1; then
    sudo -n -l 2>/dev/null && echo "WARNING: passwordless sudo rules exist for this user" || true
fi

echo
echo "=== Host identity (is this production, a VM, a container?) ==="
hostname 2>/dev/null || echo "hostname: not available"
if [ -f /.dockerenv ] || [ -f /run/.containerenv ]; then
    echo "Environment: running inside a container"
fi
if command -v systemd-detect-virt >/dev/null 2>&1; then
    systemd-detect-virt 2>/dev/null || echo "Environment: bare metal or undetected virtualization"
fi
echo "Hostname naming hints (look for prod/staging/dev markers above): review manually."

echo
echo "=== Kernel and OS (for known-CVE lookup) ==="
uname -a 2>/dev/null || echo "uname: not available"
if [ -f /etc/os-release ]; then
    cat /etc/os-release
else
    echo "/etc/os-release: not present"
fi

echo
echo "=== Exact filesystem location ==="
pwd

echo
echo "=== Reminder ==="
echo "This script is read-only by design. Never modify or delete files found during"
echo "recon unless the current pipeline stage and governance/rules.md explicitly"
echo "approve the specific change."
