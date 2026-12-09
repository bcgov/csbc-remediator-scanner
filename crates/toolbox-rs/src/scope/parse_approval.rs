use super::*;
/// Validate the approval object and return an `ApprovedScope`.
pub fn parse_approval(raw: &J) -> R<ApprovedScope> {
    if raw.compact_len() > MAX_APPROVAL_BYTES {
        return Err(scope_err("approval: file is too large"));
    }
    if raw.has_dup_keys() {
        return Err(scope_err("approval: duplicate key"));
    }
    let J::Obj(_) = raw else { return Err(scope_err("approval: must be a JSON object")) };
    let present: Vec<&str> = raw.keys();
    let mut missing: Vec<&str> = KEYS.iter().filter(|k| !present.contains(k)).copied().collect();
    missing.sort_unstable();
    if let Some(first) = missing.first() {
        return Err(scope_err(format!("approval: missing field {first}")));
    }
    if present.iter().any(|k| !KEYS.contains(k) && !OPTIONAL.contains(k)) {
        return Err(scope_err("approval: unknown field"));
    }
    scan_secrets(raw, "approval")?;
    let get = |k: &str| raw.get(k).unwrap_or(&J::Null);
    let text_ok = |k: &str, check: &dyn Fn(&str) -> bool, msg: &str| -> R<String> {
        match get(k).as_str() {
            Some(s) if check(s) => Ok(s.to_string()),
            _ => Err(scope_err(msg)),
        }
    };
    if get("schema_version").as_int() != Some(1) {
        return Err(scope_err("approval: unknown schema version"));
    }
    let run_id = text_ok("run_id", &|s| fullmatch(RUN_ID, s), "approval.run_id: invalid value")?;
    let tool = text_ok("tool", &is_name, "approval.tool: invalid value")?;
    let J::Bool(placeholder) = get("placeholder") else { return Err(scope_err("approval.placeholder: must be true or false")) };
    let approver = text_ok("approver", &|s| fullmatch(APPROVER, s), "approval.approver: invalid label")?;
    let identity_ref = text_ok("identity_ref", &|s| fullmatch(IDENTITY, s), "approval.identity_ref: must be a reference name or none")?;
    let data_class = text_ok("data_class", &|s| DATA_CLASSES.contains(&s), "approval.data_class: unknown data class")?;
    let route = text_ok(
        "route",
        &|s| fullmatch(ROUTE, s) && !s.split('/').any(|p| p == ".."),
        "approval.route: invalid route",
    )?;
    let method = text_ok(
        "method",
        &|s| ALLOWED_METHODS.contains(&s),
        "approval.method: a tier 1 tool allows only GET, HEAD, OPTIONS or n/a",
    )?;
    let network_class = match raw.get("network_class") {
        None => "public".to_string(),
        Some(J::Str(s)) if NETWORK_CLASSES.contains(&s.as_str()) => s.clone(),
        Some(_) => return Err(scope_err("approval.network_class: invalid value")),
    };
    let optional_name = |k: &str, pattern: &str, msg: &str| -> R<Option<String>> {
        match raw.get(k) {
            None | Some(J::Null) => Ok(None),
            Some(J::Str(s)) if fullmatch(pattern, s) => Ok(Some(s.clone())),
            Some(_) => Err(scope_err(msg)),
        }
    };
    let egress_rule_id = optional_name("egress_rule_id", EGRESS_RULE, "approval.egress_rule_id: invalid rule id")?;
    let lab_container = optional_name("lab_container", LAB_CONTAINER, "approval.lab_container: invalid container name")?;
    let oc_tunnel = exclusive_egress(&lab_container, optional_name("oc_tunnel", OC_TUNNEL, "approval.oc_tunnel: invalid tunnel name")?)?;
    let approvals: Vec<String> = match get("approvals") {
        J::Arr(k) if !k.is_empty() && k.len() <= 16 && k.iter().all(|x| x.as_str().is_some_and(is_name)) => {
            k.iter().filter_map(J::as_str).map(str::to_string).collect()
        }
        _ => return Err(scope_err("approval.approvals: must be a list of approval kinds")),
    };
    let limits_raw = get("limits");
    let limit_keys = limits_raw.keys();
    if !matches!(limits_raw, J::Obj(_))
        || limit_keys.iter().any(|k| !LIMIT_KEYS.contains(k))
        || !limit_keys.contains(&"max_seconds")
        || !limit_keys.contains(&"max_output_bytes")
    {
        return Err(scope_err("approval.limits: needs max_seconds and max_output_bytes; no unknown keys"));
    }
    let mut limits = Vec::new();
    if let J::Obj(items) = limits_raw {
        for (key, value) in items {
            match value.as_int() {
                Some(n) if (1..=1_000_000_000).contains(&n) => limits.push((key.clone(), n as i64)),
                _ => return Err(scope_err(format!("approval.limits.{key}: must be a positive integer"))),
            }
        }
    }
    let issued_at = parse_time(get("issued_at"), "issued_at")?;
    let expires_at = parse_time(get("expires_at"), "expires_at")?;
    if expires_at <= issued_at {
        return Err(scope_err("approval: expires_at must be after issued_at"));
    }
    if expires_at - issued_at > MAX_VALIDITY_MICROS {
        return Err(scope_err("approval: validity is longer than 24 hours"));
    }
    let (host, ports, url) = parse_target(get("target"))?;
    Ok(ApprovedScope {
        run_id, tool, host, ports, url, route, method, data_class, identity_ref, limits, approver,
        issued_at, expires_at, approvals, placeholder: *placeholder, network_class, egress_rule_id, lab_container,
        oc_tunnel,
    })
}
