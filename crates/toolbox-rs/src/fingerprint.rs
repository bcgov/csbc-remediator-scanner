//! Port of tools/toolbox/fingerprint.py: passive tech detection from headers and body,
//! plus an offline CVE cross-reference (bundled cve_db.json). Pure; no network.

use crate::fingerprint_scan::{angular_scan, body_scan, header_scan};
use serde_json::{json, Value};
use std::collections::BTreeMap;

const DB: &str = include_str!("cve_db.json");
const HDR: [&str; 2] = ["server", "x-powered-by"];

/// Detect product -> version from `(name, value)` headers and the body.
pub fn detect(headers: &[(String, String)], body: &str) -> BTreeMap<String, String> {
    let mut found = BTreeMap::new();
    for name in HDR {
        for (_, v) in headers.iter().filter(|(k, _)| k.eq_ignore_ascii_case(name)) {
            header_scan(v, &mut found);
        }
    }
    let b = body.to_ascii_lowercase().into_bytes();
    body_scan(&b, "jquery", b"-/v", &mut found);
    body_scan(&b, "bootstrap", b"-/v", &mut found);
    body_scan(&b, "angularjs", b"-/v@", &mut found);
    body_scan(&b, "lodash", b"-/v@", &mut found);
    angular_scan(&b, &mut found);
    found
}

fn vkey(v: &str) -> Vec<u64> {
    v.split(|c: char| !c.is_ascii_digit()).filter(|s| !s.is_empty()).filter_map(|s| s.parse().ok()).collect()
}

/// Components and CVE findings for detected versions, like the Python output (minus `url`).
pub fn report(found: &BTreeMap<String, String>) -> Value {
    let db: Vec<Value> = serde_json::from_str(DB).unwrap_or_default();
    let s = |e: &Value, k: &str| e[k].as_str().unwrap_or("").to_string();
    let mut findings = Vec::new();
    for (prod, ver) in found {
        for e in db.iter().filter(|e| s(e, "product") == *prod && vkey(ver) < vkey(&s(e, "fixed"))) {
            let rem = format!("upgrade {prod} to >= {}", s(e, "fixed"));
            findings.push(json!({"product": prod, "version": ver, "cve": s(e, "cve"), "severity": s(e, "severity"), "remediation": rem}));
        }
    }
    let components: Vec<Value> = found.iter().map(|(p, v)| json!({"product": p, "version": v})).collect();
    json!({"components": components, "findings": findings})
}

#[cfg(test)]
#[path = "fingerprint_tests.rs"]
mod tests;
