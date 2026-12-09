use super::*;

// The three sections below were moved verbatim out of `validate_tool`, in the same order.

pub(super) fn parse_limits(field: &str, limits_raw: &J, template: &[String]) -> R<Limits> {
    if !matches!(limits_raw, J::Obj(_)) {
        return Err(catalog_err(format!("{field}.limits: must be an object")));
    }
    let mut limits = Limits::default();
    for key in LIMIT_INT_KEYS {
        if let Some(v) = limits_raw.get(key).filter(|v| **v != J::Null) {
            let n = int(v, &format!("{field}.limits.{key}"), 0, 1_000_000_000)? as i64;
            match key {
                "max_seconds" => limits.max_seconds = Some(n),
                "max_packets_per_second" => limits.max_packets_per_second = Some(n),
                "max_requests_per_second" => limits.max_requests_per_second = Some(n),
                "max_requests_total" => limits.max_requests_total = Some(n),
                "max_output_bytes" => limits.max_output_bytes = Some(n),
                "max_ports" => limits.max_ports = Some(n),
                _ => {}
            }
        }
    }
    for key in ["max_seconds", "max_output_bytes", "max_hosts"] {
        if limits_raw.get(key).and_then(J::as_int).is_none_or(|n| n < 1) {
            return Err(catalog_err(format!("{field}.limits.{key}: a limit is missing")));
        }
    }
    if limits_raw.get("max_hosts").and_then(J::as_int) != Some(1) {
        return Err(catalog_err(format!("{field}.limits.max_hosts: must be 1 (single host)")));
    }
    if limits.max_output_bytes.is_some_and(|n| i128::from(n) > MAX_OUTPUT_LIMIT) {
        return Err(catalog_err(format!("{field}.limits.max_output_bytes: above the global cap")));
    }
    let names = placeholders_of(template);
    if names.iter().any(|n| n == "max_rate") && limits.rate().is_none() {
        return Err(catalog_err(format!("{field}.limits: a rate limit is missing")));
    }
    if names.iter().any(|n| n == "port_list") && limits.max_ports.is_none_or(|n| n == 0) {
        return Err(catalog_err(format!("{field}.limits.max_ports: a limit is missing")));
    }
    Ok(limits)
}

pub(super) fn parse_network_policy(field: &str, policy: &J) -> R<String> {
    if !matches!(policy, J::Obj(_)) {
        return Err(catalog_err(format!("{field}.network_policy: must be an object")));
    }
    if policy.get("other_egress").and_then(J::as_str) != Some("deny") {
        return Err(catalog_err(format!("{field}.network_policy: other egress must be deny")));
    }
    if let Some(rule) = policy.get("egress_rule_id").filter(|r| **r != J::Null) {
        if !rule.as_str().is_some_and(|s| fullmatch(EGRESS_RULE, s)) {
            return Err(catalog_err(format!("{field}.network_policy.egress_rule_id: must be null or a rule id")));
        }
    }
    let egress_mode = match policy.get("egress_mode") {
        None => "internal",
        Some(J::Str(m)) if m == "internal" || m == "internal_lab" => m.as_str(),
        Some(_) => return Err(catalog_err(format!("{field}.network_policy.egress_mode: must be internal or internal_lab"))),
    };
    Ok(egress_mode.to_string())
}

pub(super) fn parse_oc_tunnel(field: &str, policy: &J) -> R<bool> {
    match policy.get("oc_tunnel") {
        None => Ok(false),
        Some(J::Bool(b)) => Ok(*b),
        Some(_) => Err(catalog_err(format!("{field}.network_policy.oc_tunnel: must be true or false"))),
    }
}

pub(super) fn parse_parser<'a>(field: &str, raw: &'a J, parser: &J) -> R<&'a str> {
    object(parser, &format!("{field}.parser"), &["id", "status"], None)?;
    let implemented = match parser.get("status").and_then(J::as_str) {
        Some("implemented") => true,
        Some("unimplemented") => false,
        _ => return Err(catalog_err(format!("{field}.parser.status: invalid value"))),
    };
    if parser.get("id").is_some_and(|i| *i != J::Null && i.as_str().is_none()) {
        return Err(catalog_err(format!("{field}.parser.id: must be a string or null")));
    }

    let validation = match raw.get("parser_status") {
        None => "unimplemented",
        Some(J::Str(s)) if PARSER_VALIDATION.contains(&s.as_str()) => s.as_str(),
        Some(_) => return Err(catalog_err(format!("{field}.parser_status: invalid value"))),
    };
    if validation != "unimplemented" && !implemented {
        return Err(catalog_err(format!("{field}.parser_status: a parser that is not implemented cannot be validated")));
    }
    Ok(validation)
}
