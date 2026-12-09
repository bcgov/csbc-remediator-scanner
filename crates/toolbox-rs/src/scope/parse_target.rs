use super::*;

pub(super) fn parse_target(target: &J) -> R<(String, Vec<i64>, Option<Url>)> {
    let keys: BTreeSet<&str> = target.keys().into_iter().collect();
    let host_ports: BTreeSet<&str> = ["host", "ports"].into_iter().collect();
    let url_only: BTreeSet<&str> = ["url"].into_iter().collect();
    if !matches!(target, J::Obj(_)) || (keys != host_ports && keys != url_only) {
        return Err(scope_err("approval.target: needs exactly host and ports, or url"));
    }
    if let Some(url) = target.get("url") {
        let text = url.as_str().ok_or_else(|| wrap_target(argv_err("url: must be a short string")))?;
        let parsed = parse_url(text).map_err(wrap_target)?;
        return Ok((parsed.host.clone(), vec![parsed.port], Some(parsed)));
    }
    let host = match target.get("host").and_then(J::as_str) {
        Some(h) => validate_host(h, false).map_err(wrap_target)?.1,
        None => return Err(wrap_target(argv_err("target: must be one host name or address"))),
    };
    let ports = match target.get("ports") {
        Some(J::Arr(p)) if !p.is_empty() && p.len() <= 100 => p,
        _ => return Err(scope_err("approval.target.ports: must be a short list")),
    };
    if ports.iter().any(|p| p.as_int().is_none()) {
        return Err(scope_err("approval.target.ports: must be integers"));
    }
    let mut set = BTreeSet::new();
    for p in ports {
        set.insert(parse_port_int(p.as_int().unwrap_or(0)).map_err(wrap_target)?);
    }
    Ok((host, set.into_iter().collect(), None))
}

pub(super) fn exclusive_egress(lab: &Option<String>, oc: Option<String>) -> R<Option<String>> {
    if lab.is_some() && oc.is_some() {
        return Err(scope_err("approval: lab_container and oc_tunnel are mutually exclusive"));
    }
    Ok(oc)
}
