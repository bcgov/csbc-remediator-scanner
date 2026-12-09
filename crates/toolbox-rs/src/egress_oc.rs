//! Pure rules of the oc_tunnel egress mode (passive scans of OpenShift apps through the local tunnel).

use crate::catalog::Tool;
use crate::egress::lab_host_name;
use crate::errors::{runner_err, OC_TUNNEL, R};
use crate::regex::fullmatch;
use crate::scope::ApprovedScope;

const OC_DATA_CLASSES: [&str; 3] = ["synthetic", "public", "internal"];

/// Refuse unless oc_tunnel mode is allowed. Returns the alias host (`<oc_tunnel>.test`).
pub fn require_oc_tunnel(tool: &Tool, scope: &ApprovedScope, oc_tunnel: &str, port: i64) -> R<String> {
    if !fullmatch(OC_TUNNEL, oc_tunnel) {
        return Err(runner_err("oc_tunnel: the tunnel name is invalid"));
    }
    if !tool.oc_tunnel {
        return Err(runner_err("oc_tunnel: the catalog does not allow this tool through the oc tunnel (passive tools only)"));
    }
    if scope.placeholder || !OC_DATA_CLASSES.contains(&scope.data_class.as_str()) {
        return Err(runner_err("oc_tunnel: needs a real approval with data class synthetic, public or internal"));
    }
    let host = scope.url.as_ref().map_or(&scope.host, |u| &u.host);
    if !lab_host_name(host) || *host != format!("{oc_tunnel}.test") {
        return Err(runner_err("oc_tunnel: the approved host must be <oc_tunnel>.test"));
    }
    if scope.oc_tunnel.as_deref() != Some(oc_tunnel) {
        return Err(runner_err("oc_tunnel: the approval oc_tunnel differs from the tunnel"));
    }
    if scope.ports.as_slice() != [port] {
        return Err(runner_err("oc_tunnel: the approved port must be the tunnel port only"));
    }
    Ok(host.clone())
}
