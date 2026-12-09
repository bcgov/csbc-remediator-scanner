//! Pure verdict computation. The agent never sets the verdict.
use crate::{g, py_str, R};
use serde_json::{json, Map, Value};

fn r(status: &str, reason: String) -> R<Value> {
    Ok(json!({"status": status, "reason": reason}))
}

fn is(f: &Map<String, Value>, k: &str, b: bool) -> bool {
    g(f, k) == &Value::Bool(b)
}

fn tag(a: &Map<String, Value>, prefix: &str) -> R<String> {
    let id = py_str(g(a, "id")).ok_or("attempts: id not representable")?;
    Ok(format!("{prefix}{id}"))
}

fn outcome(a: &Map<String, Value>, o: &str) -> bool {
    g(a, "outcome").as_str() == Some(o)
}

/// Evaluate the 12-row table top to bottom; first match wins.
pub fn decide(facts: &Value) -> R<Value> {
    let Some(f) = facts.as_object().filter(|f| is(f, "invalid", false)) else {
        return r("blocked", "invalid_or_unapproved".into());
    };
    if !is(f, "control_established", true) {
        return r("undetermined", "control_unestablished".into());
    }
    if !is(f, "incomplete", false) {
        return r("undetermined", "incomplete".into());
    }
    if !is(f, "control_lost", false) {
        return r("undetermined", "control_lost".into());
    }
    let (Some(primary), Some(attempts)) = (g(f, "primary").as_array(), g(f, "attempts").as_array())
    else {
        return r("undetermined", "insufficient".into());
    };
    if primary.is_empty() || !primary.iter().all(Value::is_boolean) {
        return r("undetermined", "insufficient".into());
    }
    let seen = primary.contains(&Value::Bool(true));
    if seen && primary.contains(&Value::Bool(false)) {
        return r("undetermined", "unstable".into());
    }
    if !seen {
        return r("not_reproduced", "claim_not_observed".into());
    }
    let atts: Vec<&Map<String, Value>> = attempts.iter().filter_map(Value::as_object).collect();
    if atts.len() != attempts.len() {
        return Err("attempts: expected objects".to_string());
    }
    let refuted: Vec<_> = atts.iter().copied().filter(|a| outcome(a, "refuted")).collect();
    for a in &refuted {
        if is(a, "reproduced", true) && g(a, "on_refute").as_str() == Some("not_reproduced") {
            return r("not_reproduced", tag(a, "refuted_by:")?);
        }
    }
    if refuted.iter().any(|a| !is(a, "reproduced", true)) {
        return r("undetermined", "unstable".into());
    }
    if let Some(a) = refuted.iter().find(|a| g(a, "on_refute").as_str() == Some("undetermined")) {
        return r("undetermined", tag(a, "conflict:")?);
    }
    if let Some(a) = atts.iter().find(|a| is(a, "required", true) && outcome(a, "void")) {
        return r("undetermined", tag(a, "refutation_void:")?);
    }
    let held: Vec<_> = atts.iter().filter(|a| outcome(a, "held") && !is(a, "write", true)).collect();
    let req_ok = atts.iter().filter(|a| is(a, "required", true)).all(|a| outcome(a, "held"));
    let mut kinds: Vec<&Value> = Vec::new();
    for a in &held {
        let k = g(a, "kind");
        if k.is_array() || k.is_object() {
            return Err("attempts: kind not hashable".to_string());
        }
        if !kinds.contains(&k) && k != &json!("none") {
            kinds.push(k);
        }
    }
    if refuted.is_empty() && req_ok && kinds.len() >= 2 {
        return r("confirmed", format!("survived:{}/{}", held.len(), atts.len()));
    }
    r("undetermined", "insufficient".into())
}

/// Static worst-case request count (primary probes target @control).
pub fn worst_case_requests(rc: &Value) -> Option<i64> {
    let c = rc.get("control")?;
    let cands = i64::try_from(c.get("candidates")?.as_array()?.len()).ok()?;
    let redirects = c.get("max_redirects")?.as_i64()?;
    let repeats = rc.get("stability")?.get("repeats")?.as_i64()?;
    let costs = rc.get("refutations")?.as_array()?.iter()
        .map(|a| a.get("follow").and_then(Value::as_i64).map(|f| 2 * (f + 1)))
        .collect::<Option<Vec<i64>>>()?;
    let worst = costs.iter().copied().max()?;
    Some(cands * (redirects + 1) + repeats + costs.iter().sum::<i64>() + worst + 1)
}
