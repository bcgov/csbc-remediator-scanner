//! The single method allowlist shared by recipe validation and the request sender.
use crate::R;

/// Never change target state; the default when `--methods` is absent.
pub const READ_ONLY: [&str; 3] = ["GET", "HEAD", "OPTIONS"];
/// Change target state; allowed only when `--methods` names them (Python passes the approved list).
pub const WRITE: [&str; 4] = ["POST", "PUT", "DELETE", "PATCH"];
/// The methods used when `--methods` is absent: read-only, never all seven.
pub const DEFAULT_METHODS: [&str; 3] = READ_ONLY;

pub fn default_methods() -> Vec<String> {
    DEFAULT_METHODS.iter().map(|m| m.to_string()).collect()
}

/// Parse a comma list (the `--methods` value); absent means the read-only default.
pub fn parse(list: Option<&str>) -> R<Vec<String>> {
    let Some(list) = list else { return Ok(default_methods()) };
    let methods: Vec<String> = list.split(',').map(|m| m.trim().to_ascii_uppercase()).collect();
    let known = |m: &String| READ_ONLY.contains(&m.as_str()) || WRITE.contains(&m.as_str());
    if !methods.iter().all(known) {
        return Err(format!("--methods: expected a comma list of {READ_ONLY:?} or {WRITE:?}"));
    }
    Ok(methods)
}

pub fn allowed(methods: &[String], method: &str) -> bool {
    methods.iter().any(|m| m == method)
}
