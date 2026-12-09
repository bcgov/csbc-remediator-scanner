//! Pure evaluation of closed-grammar expectations against one observation.
use crate::{g, py_str, NULL, OPS, R};
use serde_json::{Map, Value};

const KEYS: [&str; 3] = ["header", "meta_csp", "status_class"];

fn header(spec: &Value, obs: &Map<String, Value>) -> R<Option<bool>> {
    let Some(headers) = obs.get("headers").and_then(Value::as_array) else { return Ok(None) };
    let Some(spec) = spec.as_object() else { return Ok(None) };
    let Some(op) = g(spec, "op").as_str().filter(|o| OPS.contains(o)) else {
        return Ok(None);
    };
    let Some(name) = g(spec, "name").as_str().map(str::to_lowercase) else { return Ok(None) };
    let mut values = Vec::new();
    for pair in headers {
        let p = match pair.as_array() {
            Some(p) if p.len() == 2 => p,
            _ => return Ok(None),
        };
        if let (Some(n), Some(v)) = (p.first().and_then(Value::as_str), p.get(1)) {
            if n.to_lowercase() == name {
                values.push(py_str(v).ok_or("probe: header value not representable")?);
            }
        }
    }
    match op {
        "absent" => return Ok(Some(values.is_empty())),
        "present" => return Ok(Some(!values.is_empty())),
        _ => {}
    }
    let Some(wanted) = g(spec, "value").as_str() else { return Ok(None) };
    Ok(Some(if op == "contains" {
        values.iter().any(|v| v.to_lowercase().contains(&wanted.to_lowercase()))
    } else {
        values.iter().any(|v| wanted == v.trim())
    }))
}

fn int_of(v: &Value) -> Option<i128> {
    v.as_i64().map(i128::from).or_else(|| v.as_u64().map(i128::from))
}

fn one(key: &str, spec: &Value, obs: &Map<String, Value>) -> R<Option<bool>> {
    Ok(match key {
        "header" => return header(spec, obs),
        "meta_csp" => match (g(obs, "meta_csp").as_bool(), spec.as_bool()) {
            (Some(got), Some(want)) => Some(got == want),
            _ => None,
        },
        _ => match (int_of(g(obs, "status")), int_of(spec)) {
            (Some(s), Some(c)) => Some(s.div_euclid(100) == c),
            _ => None,
        },
    })
}

/// True/False, or None when the observation cannot answer.
pub fn evaluate(exp: &Value, obs: &Value) -> R<Option<bool>> {
    let (Some(exp), Some(obs)) = (exp.as_object(), obs.as_object()) else { return Ok(None) };
    if exp.is_empty() || exp.keys().any(|k| !KEYS.contains(&k.as_str())) {
        return Ok(None);
    }
    let mut results = Vec::new();
    for (k, v) in exp {
        results.push(one(k, v, obs)?);
    }
    if results.contains(&Some(false)) {
        return Ok(Some(false));
    }
    Ok(if results.contains(&None) { None } else { Some(true) })
}

/// True only when prediction and refutes_if provably cannot both hold.
pub fn disjoint(pred: &Map<String, Value>, rf: &Map<String, Value>) -> bool {
    if pred.len() != 1 || rf.len() != 1 {
        return false;
    }
    let (Some((pk, pv)), Some((rk, rv))) = (pred.iter().next(), rf.iter().next()) else {
        return false;
    };
    let f = |v: &Value, k: &str| v.get(k).unwrap_or(&NULL).as_str().map(str::to_string);
    if pk == "meta_csp" && rk == "meta_csp" {
        return pv != rv;
    }
    if pk == "header" && rk == "header" && f(pv, "name") == f(rv, "name") {
        return (f(pv, "op").as_deref() == Some("absent"))
            != (f(rv, "op").as_deref() == Some("absent"));
    }
    pk == "header"
        && rk == "meta_csp"
        && rv == &Value::Bool(true)
        && f(pv, "name").as_deref() == Some("content-security-policy")
        && f(pv, "op").as_deref() == Some("absent")
}
