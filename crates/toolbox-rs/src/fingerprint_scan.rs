//! Scanners for fingerprint.rs (hand-written equivalents of the Python regexes).

use std::collections::BTreeMap;

const HDR_PRODUCTS: [&str; 7] = ["nginx", "apache", "php", "express", "gunicorn", "werkzeug", "flask"];

/// `\d+\.\d+` plus an optional `.\d+` (or required, when `three`), greedy.
pub(crate) fn version(b: &[u8], mut i: usize, three: bool) -> Option<String> {
    let start = i;
    let mut parts = 0;
    loop {
        let d = i;
        while i < b.len() && b[i].is_ascii_digit() {
            i += 1;
        }
        if i == d {
            break;
        }
        parts += 1;
        if parts < 3 && i + 1 < b.len() && b[i] == b'.' && b[i + 1].is_ascii_digit() {
            i += 1;
        } else {
            break;
        }
    }
    let ok = parts >= if three { 3 } else { 2 };
    ok.then(|| String::from_utf8_lossy(&b[start..i]).into_owned())
}

fn put(found: &mut BTreeMap<String, String>, p: &str, v: String) {
    found.entry(p.to_string()).or_insert(v);
}

pub(crate) fn header_scan(text: &str, found: &mut BTreeMap<String, String>) {
    let b = text.to_ascii_lowercase().into_bytes();
    for i in 0..b.len() {
        for p in HDR_PRODUCTS.iter() {
            let n = p.len();
            if b[i..].starts_with(p.as_bytes()) && i + n < b.len() && (b[i + n] == b'/' || b[i + n] == b' ') {
                let mut j = i + n + 1;
                while j < b.len() && (b[j].is_ascii_digit() || b[j] == b'.') {
                    j += 1;
                }
                if j > i + n + 1 {
                    put(found, p, String::from_utf8_lossy(&b[i + n + 1..j]).into_owned());
                }
            }
        }
    }
}

/// `name[-.\w/]*?[seps]VERSION` (lazy), the shape of the jquery/bootstrap/lodash patterns.
pub(crate) fn body_scan(b: &[u8], name: &str, seps: &[u8], found: &mut BTreeMap<String, String>) {
    for i in 0..b.len() {
        if !b[i..].starts_with(name.as_bytes()) {
            continue;
        }
        let mut k = i + name.len();
        while k < b.len() {
            if seps.contains(&b[k]) {
                if let Some(v) = version(b, k + 1, false) {
                    put(found, name, v);
                    break;
                }
            }
            if !(b[k].is_ascii_alphanumeric() || b"_-./".contains(&b[k])) {
                break;
            }
            k += 1;
        }
    }
}

/// `angular\.js[^\n]{0,20}?v?\d+\.\d+\.\d+`
pub(crate) fn angular_scan(b: &[u8], found: &mut BTreeMap<String, String>) {
    for i in 0..b.len() {
        if !b[i..].starts_with(b"angular.js") {
            continue;
        }
        for g in 0..=20 {
            let k = i + 10 + g;
            if k > b.len() || b[i + 10..k].contains(&b'\n') {
                break;
            }
            let v = (k < b.len() && b[k] == b'v').then(|| version(b, k + 1, true)).flatten().or_else(|| version(b, k, true));
            if let Some(v) = v {
                put(found, "angularjs", v);
                break;
            }
        }
    }
}
