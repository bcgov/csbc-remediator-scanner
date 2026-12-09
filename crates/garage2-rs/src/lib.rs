//! Garage 2.0: recipe validation, probe evaluation, verdict, and the runner that sends the requests.
//! The id pattern, text/path grammar and all caps live here, in one place.
use serde_json::{Map, Value};

pub mod cli;
pub mod control;
pub mod fetch;
pub mod grammar;
pub mod methods;
pub mod probes;
pub mod refute;
pub mod result;
pub mod runner;
pub mod schema;
pub mod verdict;
pub mod wire;

/// Errors are plain text messages.
pub type R<T> = Result<T, String>;

pub static NULL: Value = Value::Null;

pub const SCHEMA: &str = "garage2.recipe/v1";
// Id pattern: ^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$ (first char alphanumeric).
pub const ID_MAX_LEN: usize = 80;
// Text: 1-200 chars of 0x20-0x7e. Path: "/" then 0-199 chars of 0x21-0x7e.
pub const TEXT_MAX_LEN: usize = 200;
pub const PATH_MAX_LEN: usize = 200;
pub const DEFAULT_MAX_REQUESTS: i64 = 20;
pub const CANDIDATES: (usize, usize) = (1, 3);
pub const REFUTATIONS: (usize, usize) = (2, 6);
pub const ORIGINS: [&str; 2] = ["https://csbc-probe.invalid", "https://csbc-probe2.invalid"];
pub const HEADERS: [&str; 11] = [
    "server", "x-powered-by", "x-aspnet-version", "strict-transport-security",
    "x-content-type-options", "x-frame-options", "content-security-policy",
    "content-type", "location", "content-security-policy-report-only",
    "access-control-allow-origin",
];
pub const KINDS: [&str; 6] = ["method", "route", "redirect", "error_page", "meta", "none"];
pub const OPS: [&str; 4] = ["absent", "present", "contains", "equals"];

/// Map lookup where a missing key reads as null.
pub fn g<'a>(m: &'a Map<String, Value>, k: &str) -> &'a Value {
    m.get(k).unwrap_or(&NULL)
}

/// Text of the JSON values whose rendering is unambiguous (None/True/False/integers/strings).
pub fn py_str(v: &Value) -> Option<String> {
    match v {
        Value::Null => Some("None".to_string()),
        Value::Bool(b) => Some(if *b { "True" } else { "False" }.to_string()),
        Value::String(s) => Some(s.clone()),
        Value::Number(n) if n.is_i64() || n.is_u64() => Some(n.to_string()),
        _ => None,
    }
}
