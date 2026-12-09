use super::*;

/// Schemathesis method filter: GET only through an OC tunnel, every method in the Docker sandbox.
pub fn allowed_methods(scope: &ApprovedScope) -> &'static str {
    if scope.oc_tunnel.is_some() { "GET" } else { "[A-Z]+" }
}

/// Values the approval already fixes. Other values need an explicit setting.
pub fn default_values(tool: &Tool, scope: &ApprovedScope) -> BTreeMap<String, Value> {
    let mut values = BTreeMap::new();
    let names = tool.placeholders();
    let has = |n: &str| names.iter().any(|x| x == n);
    if has("target_host") {
        values.insert("target_host".to_string(), Value::Str(scope.host.clone()));
    }
    if let (true, Some(u)) = (has("target_url"), &scope.url) {
        values.insert("target_url".to_string(), Value::Str(format!("{}://{}:{}{}", u.scheme, u.host, u.port, u.path)));
    }
    if let (true, Some(u)) = (has("openapi_url"), &scope.url) {
        values.insert("openapi_url".to_string(), Value::Str(format!("{}://{}:{}{}", u.scheme, u.host, u.port, u.path)));
    }
    if has("http_methods") {
        values.insert("http_methods".to_string(), Value::Str(allowed_methods(scope).to_string()));
    }
    if has("port_list") {
        let ports: Vec<String> = scope.ports.iter().map(i64::to_string).collect();
        values.insert("port_list".to_string(), Value::Str(ports.join(",")));
    }
    if has("max_rate") {
        if let Some(cap) = rate_cap(tool, scope) {
            values.insert("max_rate".to_string(), Value::Int(cap));
        }
    }
    if has("host_timeout_s") {
        values.insert("host_timeout_s".to_string(), Value::Int(seconds_cap(tool, scope)));
    }
    if has("max_minutes") {
        values.insert("max_minutes".to_string(), Value::Int(1.max(seconds_cap(tool, scope).div_euclid(60))));
    }
    values
}

/// Fill the template with validated values. Return the final argv list.
pub fn build_argv(tool: &Tool, scope: &ApprovedScope, values: &BTreeMap<String, Value>) -> R<Vec<String>> {
    let names = placeholders_of(&tool.template);
    if values.keys().any(|k| !names.contains(k)) {
        return Err(argv_err("values: an extra argument is not accepted"));
    }
    if let Some(missing) = names.iter().find(|n| !values.contains_key(*n)) {
        return Err(argv_err(format!("values: missing value for {missing}")));
    }
    let mut checked: BTreeMap<&str, String> = BTreeMap::new();
    for name in &names {
        checked.insert(name, validate_value(name, &values[name], tool, scope)?);
    }
    let argv: Vec<String> = tool.template.iter().map(|t| fill(t, &checked)).collect();
    check_final_argv(tool, &argv)?;
    Ok(argv)
}

/// `re.sub(r"\{([^{}]*)\}", ...)`: replace each placeholder by its checked text.
pub(super) fn fill(token: &str, checked: &BTreeMap<&str, String>) -> String {
    let c: Vec<char> = token.chars().collect();
    let mut out = String::new();
    let mut i = 0;
    while i < c.len() {
        if c[i] == '{' {
            if let Some(off) = c[i + 1..].iter().position(|x| *x == '{' || *x == '}') {
                if c[i + 1 + off] == '}' {
                    let name: String = c[i + 1..i + 1 + off].iter().collect();
                    out.push_str(checked.get(name.as_str()).map_or("", String::as_str));
                    i += off + 2;
                    continue;
                }
            }
        }
        out.push(c[i]);
        i += 1;
    }
    out
}
