//! One refutation attempt, re-run once when it refutes.
use crate::fetch::Net;
use crate::probes;
use serde_json::Value;

fn once(net: &mut Net, a: &Value, control: &str) -> Result<(&'static str, i64), ()> {
    let path = match a["path"].as_str().ok_or(())? {
        "@control" => control,
        p => p,
    };
    let hops = a["follow"].as_i64().unwrap_or(0);
    let (obs, _) = net.follow_as(a["origin"].as_str(), a["method"].as_str().ok_or(())?, path, hops)?;
    let ev = |k: &str| probes::evaluate(&a[k], &obs).ok().flatten();
    let outcome = match (ev("valid_if"), ev("refutes_if")) {
        (Some(true), Some(true)) => "refuted",
        (Some(true), Some(false)) => "held",
        _ => "void",
    };
    Ok((outcome, obs["status"].as_i64().unwrap_or(0)))
}

/// Kind of an attempt, derived from its request (the agent's label is ignored).
pub fn derived_kind(a: &Value) -> &'static str {
    let meta = ["valid_if", "refutes_if"].iter().any(|k| a[*k].get("meta_csp").is_some());
    let p = a["path"].as_str().unwrap_or("");
    let nf = p.strip_prefix("/g2-nf-").map_or(false, |h| h.len() == 8 && h.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')));
    if meta { "meta" }
    else if a["method"] != "GET" { "method" }
    else if a["follow"].as_i64().unwrap_or(0) > 0 { "redirect" }
    else if nf { "error_page" }
    else if p != "@control" { "route" }
    else { "none" }
}

/// Returns (outcome, reproduced, http_status of the first run).
pub fn run(net: &mut Net, a: &Value, control: &str) -> Result<(&'static str, bool, i64), ()> {
    let (first, status) = once(net, a, control)?;
    if first != "refuted" {
        return Ok((first, false, status));
    }
    let (second, _) = once(net, a, control)?;
    Ok((first, second == "refuted", status))
}
