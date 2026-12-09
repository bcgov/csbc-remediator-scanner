use super::*;

pub(super) fn same_origin(name: &str, parsed: &Url, scope: &ApprovedScope) -> R<()> {
    let Some(approved) = &scope.url else { return Err(argv_err(format!("{name}: the approval names no URL"))) };
    for (key, same) in [
        ("scheme", parsed.scheme == approved.scheme),
        ("host", parsed.host == approved.host),
        ("port", parsed.port == approved.port),
    ] {
        if !same {
            return Err(argv_err(format!("{name}: {key} is outside the approved target")));
        }
    }
    if !route_allows(scope, &parsed.path) {
        return Err(argv_err(format!("{name}: path is outside the approved route")));
    }
    Ok(())
}

/// Validate one value by placeholder type. Return the argv text.
pub fn validate_value(name: &str, value: &Value, tool: &Tool, scope: &ApprovedScope) -> R<String> {
    if !PLACEHOLDER_TYPES.contains(&name) {
        return Err(argv_err("free-form placeholder refused"));
    }
    match name {
        "target_host" => {
            let text = scan(name, value)?;
            let (_kind, host) = validate_host(&text, false)?;
            if host != scope.host {
                return Err(argv_err(format!("{name}: outside the approved target")));
            }
            Ok(host)
        }
        "target_url" | "openapi_url" => {
            let text = scan(name, value)?;
            same_origin(name, &parse_url(&text)?, scope)?;
            Ok(text)
        }
        "port_list" => {
            let text = scan(name, value)?;
            if !fullmatch(PORT_LIST, &text) {
                return Err(argv_err(format!("{name}: must be a comma list of ports")));
            }
            let ports = text.split(',').map(parse_port_str).collect::<R<Vec<i64>>>()?;
            let mut unique = ports.clone();
            unique.sort_unstable();
            unique.dedup();
            if unique.len() != ports.len() {
                return Err(argv_err(format!("{name}: duplicate port")));
            }
            if ports.len() as i64 > tool.limits.max_ports.unwrap_or(0) {
                return Err(argv_err(format!("{name}: too many ports for this tool")));
            }
            if ports.iter().any(|p| !scope.ports.contains(p)) {
                return Err(argv_err(format!("{name}: a port is outside the approved ports")));
            }
            Ok(ports.iter().map(i64::to_string).collect::<Vec<_>>().join(","))
        }
        "max_rate" => {
            let cap = rate_cap(tool, scope).ok_or_else(|| argv_err(format!("{name}: no value is allowed by the limits")))?;
            integer(name, value, 1, cap)
        }
        "host_timeout_s" => integer(name, value, 1, seconds_cap(tool, scope)),
        "max_minutes" => integer(name, value, 1, seconds_cap(tool, scope).div_euclid(60)),
        "http_methods" => match value {
            Value::Str(s) if s == allowed_methods(scope) => Ok(s.clone()),
            _ => Err(argv_err(format!("{name}: not allowed for this approval"))),
        },
        "spider_minutes" => integer(name, value, 1, 10),
        _ => Err(argv_err("placeholder has no validator")),
    }
}
