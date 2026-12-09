use super::*;

pub(super) const MAX_REQUEST_BYTES: u64 = 1_048_576;

pub(super) const REQUEST_KEYS: [&str; 8] = ["op", "tool_id", "approval", "run_id", "now", "method", "identity_ref", "values"];

pub(super) const CLOCK_ERROR: &str = "now: must be YYYY-MM-DDTHH:MM:SSZ";

pub(super) fn error_line(reason: &str) -> (i32, String) {
    (3, json!({"verdict": "error", "reason": reason}).to_string())
}

pub(super) fn deny_line(f: &Fault) -> (i32, String) {
    (2, json!({"verdict": "deny", "kind": f.kind.name(), "reason": f.reason}).to_string())
}

/// Read the request: at most 1 MiB, UTF-8, one JSON object, no duplicate key
/// outside the approval (a duplicate inside the approval is a scope refusal later).
pub(super) fn read_request() -> Result<J, String> {
    let mut data = Vec::new();
    std::io::stdin()
        .lock()
        .take(MAX_REQUEST_BYTES + 1)
        .read_to_end(&mut data)
        .map_err(|_| "stdin cannot be read".to_string())?;
    if data.len() as u64 > MAX_REQUEST_BYTES {
        return Err("request is larger than 1 MiB".to_string());
    }
    let text = std::str::from_utf8(&data).map_err(|_| "request is not valid UTF-8".to_string())?;
    let request = J::parse(text).map_err(|_| "request is not valid JSON".to_string())?;
    let J::Obj(pairs) = &request else { return Err("request is not a JSON object".to_string()) };
    let mut seen = std::collections::HashSet::new();
    if pairs.iter().any(|(k, _)| !seen.insert(k.as_str())) {
        return Err("request has a duplicate key".to_string());
    }
    if request.get("values").is_some_and(J::has_dup_keys) {
        return Err("request values have a duplicate key".to_string());
    }
    Ok(request)
}

pub(super) fn fact<'a>(request: &'a J, key: &str) -> Fact<'a> {
    match request.get(key) {
        None | Some(J::Null) => None,
        Some(J::Str(s)) => Some(Some(s)),
        Some(_) => Some(None),
    }
}

pub(super) fn value_of(j: &J) -> Value {
    match j {
        J::Str(s) => Value::Str(s.clone()),
        J::Int(n) => Value::Int(*n),
        J::Bool(_) => Value::Bool,
        _ => Value::Other,
    }
}
