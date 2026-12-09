use super::*;

/// A call fact that the approval must equal: `None` = not given, `Some(None)` = given but not a string.
pub type Fact<'a> = Option<Option<&'a str>>;

pub(super) fn differs(fact: Fact, approved: &str) -> bool {
    fact.is_some_and(|f| f != Some(approved))
}

/// Check an `ApprovedScope` against the catalog tool and the call.
pub fn authorize(tool: &Tool, scope: &ApprovedScope, run_id: Fact, now: i64, method: Fact, identity_ref: Fact) -> R<()> {
    if tool.tier != 1 {
        return Err(scope_err(TIER_REFUSED));
    }
    if scope.tool != tool.id {
        return Err(scope_err("approval: it names a different tool"));
    }
    if differs(run_id, &scope.run_id) {
        return Err(scope_err("approval: it names a different run id"));
    }
    if now < scope.issued_at {
        return Err(scope_err("approval: not yet valid"));
    }
    if now >= scope.expires_at {
        return Err(scope_err("approval: expired"));
    }
    for kind in &tool.required_approvals {
        if !scope.approvals.contains(kind) {
            return Err(scope_err(format!("approval: required approval kind missing: {kind}")));
        }
    }
    if differs(method, &scope.method) {
        return Err(scope_err("approval: the call method differs from the approved method"));
    }
    if differs(identity_ref, &scope.identity_ref) {
        return Err(scope_err("approval: the call identity differs from the approved identity"));
    }
    let actual = classify_host(&scope.host);
    if scope.network_class != actual {
        return Err(scope_err(format!("approval: the target is {actual}; the approval must list network_class {actual}")));
    }
    if scope.placeholder && actual == "metadata" {
        return Err(scope_err("approval: a placeholder approval cannot name a metadata target"));
    }
    if is_bare_name(&scope.host) && scope.host != "localhost" {
        return Err(scope_err("approval: a bare single-label host name is not allowed; use a full name or an address"));
    }
    if scope.placeholder {
        if !is_lab_host(&scope.host) {
            return Err(scope_err("approval: a placeholder approval is allowed only for the synthetic lab"));
        }
        if scope.data_class != "synthetic" {
            return Err(scope_err("approval: a placeholder approval needs data class synthetic"));
        }
    }
    let tool_seconds = tool.limits.max_seconds.unwrap_or(0);
    if scope.limit("max_seconds").unwrap_or(0) > tool_seconds {
        return Err(scope_err("approval: max_seconds is above the tool limit"));
    }
    if scope.limit("max_output_bytes").unwrap_or(0) > tool.limits.max_output_bytes.unwrap_or(0) {
        return Err(scope_err("approval: max_output_bytes is above the tool limit"));
    }
    if let (Some(have), Some(rate)) = (scope.limit("max_rate"), tool.limits.rate()) {
        if have > rate {
            return Err(scope_err("approval: max_rate is above the tool limit"));
        }
    }
    if let (Some(have), Some(total)) = (scope.limit("max_requests_total"), tool.limits.max_requests_total.filter(|n| *n != 0)) {
        if have > total {
            return Err(scope_err("approval: max_requests_total is above the tool limit"));
        }
    }
    Ok(())
}

/// True when a URL path is inside the approved route.
pub fn route_allows(scope: &ApprovedScope, path: &str) -> bool {
    let route = scope.route.as_str();
    if route == "n/a" {
        return false;
    }
    let base = route.trim_end_matches('/');
    base.is_empty() || path == base || path.starts_with(&format!("{base}/")) || path == route
}
