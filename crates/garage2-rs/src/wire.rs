//! Response parsing helpers: observation, meta CSP scan and Location resolution.
use serde_json::{json, Value};

pub const BODY_LIMIT: usize = 65_536;

/// Reduce a raw response to the observation; the body is scanned, never kept.
pub fn observe(raw: &[u8], head_only: bool) -> Option<Value> {
    let end = raw.windows(4).position(|w| w == b"\r\n\r\n")?;
    let head = String::from_utf8_lossy(raw.get(..end)?).into_owned();
    let body = raw.get(end + 4..).unwrap_or(&[]);
    let truncated = body.len() > BODY_LIMIT;
    let body = body.get(..BODY_LIMIT.min(body.len())).unwrap_or(&[]);
    let mut lines = head.split("\r\n");
    let first = lines.next()?;
    let status: i64 = first.strip_prefix("HTTP/")?.split_whitespace().nth(1)?.parse().ok()?;
    if (100..200).contains(&status) {
        return if status == 101 { None } else { observe(raw.get(end + 4..)?, head_only) };
    }
    if !(200..600).contains(&status) {
        return None;
    }
    let headers: Vec<(String, String)> = lines
        .filter_map(|l| l.split_once(':'))
        .map(|(n, v)| (n.trim().to_string(), v.trim().to_string()))
        .collect();
    let location = headers.iter().find(|(n, _)| n.eq_ignore_ascii_case("location"));
    let found = meta_csp(body);
    let meta = if head_only || (!found && truncated) { Value::Null } else { json!(found) };
    Some(json!({
        "status": status,
        "headers": headers,
        "meta_csp": meta,
        "location": location.map(|(_, v)| v),
    }))
}

/// True for an enforcing <meta http-equiv="content-security-policy"> tag.
pub fn meta_csp(body: &[u8]) -> bool {
    let s = String::from_utf8_lossy(body).to_lowercase();
    s.split("<meta").skip(1).any(|rest| {
        let tag = rest.split('>').next().unwrap_or("");
        tag.split("http-equiv").skip(1).any(|v| {
            let v = v.trim_start().trim_start_matches('=').trim_start();
            let v = v.trim_start_matches(['"', '\'']);
            let tail = v.strip_prefix("content-security-policy");
            tail.map_or(false, |t| !t.starts_with('-'))
        })
    })
}

/// Resolve a Location to a same-origin path with query and fragment removed.
pub fn loc_path(loc: &str, host: &str, port: u16, pinned: &str) -> Option<String> {
    let abs = loc.strip_prefix("http://").or_else(|| loc.strip_prefix("https://"));
    let path = if let Some(rest) = abs {
        let (auth, p) = match rest.find('/') {
            Some(i) => (rest.get(..i)?, rest.get(i..)?),
            None => (rest, "/"),
        };
        let auth = auth.to_lowercase();
        let same = auth == pinned.to_lowercase()
            || auth == format!("{host}:{port}").to_lowercase()
            || (port == 80 && auth == host.to_lowercase());
        if !same {
            return None;
        }
        p
    } else if loc.starts_with('/') && !loc.starts_with("//") {
        loc
    } else {
        return None;
    };
    Some(path.split(['?', '#']).next().unwrap_or("").to_string())
}
