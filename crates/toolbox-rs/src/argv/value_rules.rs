use super::*;

pub(super) const MAX_VALUE_LENGTH: usize = 2048;

pub(super) const SHELL_META: &str = ";|&$`\\<>(){}!*\"'^#";

pub(super) const PORT_LIST: &str = "^[1-9][0-9]{0,4}(?:,[1-9][0-9]{0,4})*$";

pub(super) const INT_TEXT: &str = "^(?:0|[1-9][0-9]{0,9})$";

/// A value as Python sees it: an int, a string, or something else (a bool, a float, a list...).
#[derive(Debug, Clone)]
pub enum Value {
    Int(i128),
    Str(String),
    Bool,
    Other,
}

/// Generic text checks that apply before any typed check.
pub(super) fn scan(name: &str, value: &Value) -> R<String> {
    let Value::Str(s) = value else { return Err(argv_err(format!("{name}: must be a string"))) };
    if s.is_empty() {
        return Err(argv_err(format!("{name}: must not be empty")));
    }
    if s.chars().count() > MAX_VALUE_LENGTH {
        return Err(argv_err(format!("{name}: value is too long")));
    }
    for c in s.chars() {
        let o = c as u32;
        if o < 33 || o == 127 {
            return Err(argv_err(format!("{name}: white space or control characters are not allowed")));
        }
        if o > 126 {
            return Err(argv_err(format!("{name}: only ASCII characters are allowed")));
        }
        if SHELL_META.contains(c) {
            return Err(argv_err(format!("{name}: shell metacharacters are not allowed")));
        }
    }
    if s.starts_with('-') {
        return Err(argv_err(format!("{name}: a leading dash (option-looking value) is not allowed")));
    }
    Ok(s.clone())
}

pub(super) fn integer(name: &str, value: &Value, low: i128, high: i128) -> R<String> {
    let n = match value {
        Value::Str(_) => {
            let s = scan(name, value)?;
            if !fullmatch(INT_TEXT, &s) {
                return Err(argv_err(format!("{name}: must be a plain decimal integer")));
            }
            s.parse::<i128>().map_err(|_| argv_err(format!("{name}: must be a plain decimal integer")))?
        }
        Value::Int(n) => *n,
        _ => return Err(argv_err(format!("{name}: must be an integer"))),
    };
    if high < low {
        return Err(argv_err(format!("{name}: no value is allowed by the limits")));
    }
    if !(low..=high).contains(&n) {
        return Err(argv_err(format!("{name}: outside the allowed range {low} to {high}")));
    }
    Ok(n.to_string())
}

pub(super) fn seconds_cap(tool: &Tool, scope: &ApprovedScope) -> i128 {
    let tool_cap = tool.limits.max_seconds.unwrap_or(0);
    i128::from(tool_cap.min(scope.limit("max_seconds").unwrap_or(0)))
}

/// `min(tool rate, approved max_rate)`; `None` when the tool has no rate limit.
pub(super) fn rate_cap(tool: &Tool, scope: &ApprovedScope) -> Option<i128> {
    let rate = tool.limits.rate()?;
    Some(i128::from(match scope.limit("max_rate").filter(|n| *n != 0) {
        Some(approved) => rate.min(approved),
        None => rate,
    }))
}
