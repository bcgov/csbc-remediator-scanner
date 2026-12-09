//! Closed-grammar primitives shared by recipe validation.
use crate::{g, HEADERS, ID_MAX_LEN, OPS, PATH_MAX_LEN, R, TEXT_MAX_LEN};
use serde_json::{Map, Value};

pub fn ck(ok: bool, msg: &str) -> R<()> {
    if ok { Ok(()) } else { Err(format!("recipe: {msg}")) }
}
pub fn obj<'a>(v: &'a Value, keys: &[&str], field: &str, opt: &[&str]) -> R<&'a Map<String, Value>> {
    match v.as_object() {
        Some(m) if keys.iter().all(|k| opt.contains(k) || m.contains_key(*k))
            && m.keys().all(|k| keys.contains(&k.as_str())) => Ok(m),
        _ => Err(format!("recipe: {field}: fields")),
    }
}
pub fn int(v: &Value, lo: i64, hi: i64, field: &str) -> R<i64> {
    match v.as_i64() {
        Some(n) if lo <= n && n <= hi => Ok(n),
        _ => Err(format!("recipe: {field}: range")),
    }
}
pub fn id(v: &Value) -> R<()> {
    let ok = v.as_str().map_or(false, |s| {
        let b = s.as_bytes();
        b.len() <= ID_MAX_LEN && b.first().map_or(false, u8::is_ascii_alphanumeric)
            && b.iter().all(|c| c.is_ascii_alphanumeric() || *c == b'_' || *c == b'-')
    });
    ck(ok, "invalid identifier")
}
pub fn text_ok(s: &str) -> bool {
    (1..=TEXT_MAX_LEN).contains(&s.len()) && s.bytes().all(|c| (0x20..=0x7e).contains(&c))
}
pub fn path(v: &Value, routes: &[String], token: bool) -> R<()> {
    let ok = (token && v.as_str() == Some("@control")) || v.as_str().map_or(false, |s| {
        s.len() <= PATH_MAX_LEN && s.starts_with('/') && !s.contains(['?', '#'])
            && s.bytes().all(|c| (0x21..=0x7e).contains(&c)) && routes.iter().any(|r| r.as_str() == s)
    });
    ck(ok, "path invalid or not approved")
}
fn header(x: &Value, field: &str) -> R<()> {
    let m = obj(x, &["name", "op", "value"], field, &["value"])?;
    let (name, op) = (g(m, "name").as_str().unwrap_or(""), g(m, "op").as_str().unwrap_or(""));
    ck(HEADERS.contains(&name) && OPS.contains(&op), &format!("{field}.header: invalid"))?;
    let val = g(m, "value");
    let ok = (op == "contains" || op == "equals") == m.contains_key("value")
        && (val.is_null() || val.as_str().map_or(false, text_ok));
    ck(ok, &format!("{field}.header.value: invalid"))
}
pub fn expect<'a>(v: &'a Value, keys: &[&str], field: &str) -> R<&'a Map<String, Value>> {
    let m = v.as_object().filter(|m| !m.is_empty() && m.keys().all(|k| keys.contains(&k.as_str())));
    let m = m.ok_or_else(|| format!("recipe: {field}: invalid expectation"))?;
    for (k, x) in m {
        match k.as_str() {
            "meta_csp" => ck(x.is_boolean(), &format!("{field}.meta_csp: expected bool"))?,
            "status_class" => drop(int(x, 1, 5, &format!("{field}.status_class"))?),
            _ => header(x, field)?,
        }
    }
    Ok(m)
}
