use super::*;

pub(super) fn check(request: &J, catalog_path: &str) -> R<Json> {
    if request.keys().iter().any(|k| !REQUEST_KEYS.contains(k)) {
        return Err(request_err("request: unknown field"));
    }
    if request.get("op").and_then(J::as_str) != Some("check") {
        return Err(request_err("request: op must be check"));
    }
    for key in ["tool_id", "approval"] {
        if request.get(key).is_none() {
            return Err(request_err(format!("request: missing field {key}")));
        }
    }
    let mut extra: BTreeMap<String, Value> = BTreeMap::new();
    match request.get("values") {
        None | Some(J::Null) => {}
        Some(J::Obj(pairs)) => extra.extend(pairs.iter().map(|(k, v)| (k.clone(), value_of(v)))),
        Some(_) => return Err(request_err("values: must be an object")),
    }
    let now = match request.get("now") {
        None | Some(J::Null) => now_micros(),
        Some(J::Str(s)) => parse_clock(s).ok_or_else(|| request_err(CLOCK_ERROR))?,
        Some(_) => return Err(request_err(CLOCK_ERROR)),
    };

    let catalog = load_catalog(catalog_path)?;
    let tool = catalog.require(request.get("tool_id").and_then(J::as_str))?;
    let approval = request.get("approval").unwrap_or(&J::Null);
    let scope = parse_approval(approval)?;
    authorize(tool, &scope, fact(request, "run_id"), now, fact(request, "method"), fact(request, "identity_ref"))?;
    check_parser_gate(tool, &scope)?;
    let mut values = default_values(tool, &scope);
    values.extend(extra);
    let argv = build_argv(tool, &scope, &values)?;

    let limits: serde_json::Map<String, Json> = scope.limits.iter().map(|(k, v)| (k.clone(), json!(v))).collect();
    let url = scope.url.as_ref().map_or(Json::Null, |u| {
        json!({"scheme": u.scheme, "host": u.host, "port": u.port, "path": u.path, "query": null})
    });
    Ok(json!({
        "verdict": "allow", "tool": tool.id, "tier": tool.tier, "run_id": scope.run_id,
        "labels": scope.labels(), "argv": argv,
        "scope": {
            "host": scope.host, "ports": scope.ports, "url": url, "route": scope.route,
            "method": scope.method, "data_class": scope.data_class, "identity_ref": scope.identity_ref,
            "limits": limits, "approver": scope.approver,
            "issued_at": format_stamp(scope.issued_at), "expires_at": format_stamp(scope.expires_at),
            "approvals": scope.approvals, "placeholder": scope.placeholder,
            "network_class": scope.network_class, "egress_rule_id": scope.egress_rule_id,
            "lab_container": scope.lab_container, "oc_tunnel": scope.oc_tunnel,
        }
    }))
}

/// Run one request. Returns the exit code and the single stdout line.
pub fn run(args: &[String]) -> (i32, String) {
    let [flag, catalog_path] = args else { return error_line("usage: csbc-toolbox-gate --catalog <path>") };
    if flag != "--catalog" {
        return error_line("usage: csbc-toolbox-gate --catalog <path>");
    }
    let request = match read_request() {
        Ok(r) => r,
        Err(reason) => return error_line(&reason),
    };
    match check(&request, catalog_path) {
        Ok(allow) => (0, allow.to_string()),
        Err(fault) => deny_line(&fault),
    }
}
