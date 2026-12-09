//! Pure string logic of egress.py. Everything that calls Docker or iptables
//! (`check_lab_network`, `verify_lab_network`, `default_egress_check`) stays in Python.
//! Not called by the `check` operation (the Python gate does not call it either).

use crate::catalog::Tool;
use crate::errors::{runner_err, LAB_CONTAINER, R};
use crate::regex::fullmatch;
use crate::scope::ApprovedScope;

const LAB_HOST_SUFFIXES: [&str; 3] = [".test", ".invalid", ".localhost"];

const OWNED_DATA_CLASSES: [&str; 3] = ["synthetic", "public", "internal"];

pub fn valid_lab_container(name: &str) -> bool {
    fullmatch(LAB_CONTAINER, name)
}

/// True for a lab DNS name the parent can use as a network alias.
pub fn lab_host_name(host: &str) -> bool {
    host.to_lowercase() == host && LAB_HOST_SUFFIXES.iter().any(|s| host.ends_with(s)) && host.chars().count() <= 253
}

/// Refuse unless internal_lab mode is allowed. Returns the lab host.
/// Covers both the synthetic lab (placeholder approval, data class synthetic)
/// and owned_local (real approval, data class synthetic, public or internal).
pub fn require_lab_mode(tool: &Tool, scope: &ApprovedScope, lab_container: &str) -> R<String> {
    if !valid_lab_container(lab_container) {
        return Err(runner_err("internal_lab: the lab container name is invalid"));
    }
    if tool.egress_mode != "internal" && tool.egress_mode != "internal_lab" {
        return Err(runner_err("internal_lab: the catalog egress mode does not allow a lab run"));
    }
    if scope.placeholder {
        if scope.data_class != "synthetic" {
            return Err(runner_err("internal_lab: the approval data class must be synthetic"));
        }
    } else if !OWNED_DATA_CLASSES.contains(&scope.data_class.as_str()) {
        return Err(runner_err("internal_lab: owned_local needs data class synthetic, public or internal"));
    }
    let host = scope.url.as_ref().map_or(&scope.host, |u| &u.host);
    if !lab_host_name(host) {
        return Err(runner_err(
            "internal_lab: the approved host must be a lab name (ending in .test, .invalid or .localhost)",
        ));
    }
    if scope.lab_container.as_deref() != Some(lab_container) {
        return Err(runner_err("internal_lab: the approval lab_container differs from the lab container"));
    }
    Ok(host.clone())
}

/// The exact attach, detach and inspect argv for one run: (connect, disconnect, inspect network, inspect lab).
pub fn lab_network_argv(network_name: &str, lab_container: &str, host: &str) -> [Vec<String>; 4] {
    let v = |parts: &[&str]| parts.iter().map(|s| s.to_string()).collect::<Vec<String>>();
    [
        v(&["docker", "network", "connect", "--alias", host, network_name, lab_container]),
        v(&["docker", "network", "disconnect", "--force", network_name, lab_container]),
        v(&["docker", "network", "inspect", network_name]),
        v(&["docker", "inspect", "--type", "container", lab_container]),
    ]
}
