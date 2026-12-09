use super::*;

/// Split a URL like the `_URL` regex: (scheme, host, port text, path, query text).
#[allow(clippy::type_complexity)]
pub(super) fn split_url(v: &[char]) -> Option<(String, String, Option<String>, Option<String>, Option<String>)> {
    let s: String = v.iter().collect();
    let (scheme, rest) = if let Some(r) = s.strip_prefix("https://") {
        ("https", r)
    } else {
        ("http", s.strip_prefix("http://")?)
    };
    let c: Vec<char> = rest.chars().collect();
    let run = |from: usize, ok: &dyn Fn(char) -> bool| c[from..].iter().take_while(|x| ok(**x)).count();
    let mut i = 0;
    let host_len;
    if c.first() == Some(&'[') {
        let close = c.iter().position(|x| *x == ']')?;
        let inner = &c[1..close];
        if !(2..=45).contains(&inner.len()) || !inner.iter().all(|x| x.is_ascii_hexdigit() || *x == ':' || *x == '.') {
            return None;
        }
        host_len = close + 1;
    } else {
        host_len = run(0, &|x| x.is_ascii_alphanumeric() || x == '.' || x == '-');
        if !(1..=253).contains(&host_len) {
            return None;
        }
    }
    let host: String = c[..host_len].iter().collect();
    i += host_len;
    let mut port = None;
    if c.get(i) == Some(&':') {
        let n = run(i + 1, &|x| x.is_ascii_digit());
        if !(1..=5).contains(&n) {
            return None;
        }
        port = Some(c[i + 1..i + 1 + n].iter().collect::<String>());
        i += 1 + n;
    }
    let mut path = None;
    if c.get(i) == Some(&'/') {
        let n = run(i + 1, &|x| x.is_ascii_alphanumeric() || "._~/%-".contains(x));
        if n > 200 {
            return None;
        }
        path = Some(c[i..=i + n].iter().collect::<String>());
        i += 1 + n;
    }
    let mut query = None;
    if c.get(i) == Some(&'?') {
        let n = run(i + 1, &|x| x.is_ascii_alphanumeric() || "._~%=-".contains(x));
        if !(1..=200).contains(&n) {
            return None;
        }
        query = Some(c[i + 1..i + 1 + n].iter().collect::<String>());
        i += 1 + n;
    }
    if i != c.len() {
        return None;
    }
    Some((scheme.to_string(), host, port, path, query))
}

/// Port of `parse_url(value)` with `allow_query=False` (the only use in the gate).
pub fn parse_url(value: &str) -> R<Url> {
    let chars: Vec<char> = value.chars().collect();
    if value.is_empty() || chars.len() > 2048 {
        return Err(argv_err("url: must be a short string"));
    }
    if value.starts_with('-') {
        return Err(argv_err("url: a leading dash is not allowed"));
    }
    let (scheme, host_text, port_text, path, query) = split_url(&chars).ok_or_else(|| argv_err(URL_SHAPE))?;
    let (kind, host) = validate_host(&host_text, true)?;
    let port = match port_text {
        Some(p) => parse_port_str(&p)?,
        None if scheme == "https" => 443,
        None => 80,
    };
    let path = path.unwrap_or_else(|| "/".to_string());
    let lower = path.to_lowercase();
    if path.split('/').any(|s| s == "." || s == "..")
        || path.contains("//")
        || ["%2e", "%2f", "%5c"].iter().any(|e| lower.contains(e))
    {
        return Err(argv_err("url: path traversal forms are not allowed"));
    }
    if query.is_some() {
        return Err(argv_err("url: a query is not allowed here"));
    }
    let host = if kind == "ipv6" { format!("[{host}]") } else { host };
    Ok(Url { scheme, host, port, path })
}
