use super::*;

/// One pass of `_JSON_ESC`: `\"` `\'` `\\` `\/` `\b` `\f` `\n` `\r` `\t`.
pub(super) fn unescape_json(text: &str) -> String {
    let c: Vec<char> = text.chars().collect();
    let mut out = String::new();
    let mut i = 0;
    while i < c.len() {
        if c[i] == '\\' && i + 1 < c.len() && "\"'\\/bfnrt".contains(c[i + 1]) {
            out.push(match c[i + 1] {
                'b' => '\x08',
                'f' => '\x0c',
                'n' => '\n',
                'r' => '\r',
                't' => '\t',
                other => other,
            });
            i += 2;
        } else {
            out.push(c[i]);
            i += 1;
        }
    }
    out
}

pub(super) fn variants(clean: &str) -> Vec<String> {
    let mut v = vec![clean.to_string()];
    if !clean.is_ascii() {
        v.push(clean.chars().map(confusable).collect());
    }
    if clean.contains('%') {
        v.push(unquote(clean));
    }
    if clean.contains('\\') {
        if clean.contains("\\u") || clean.contains("\\x") {
            v.push(unescape_u(clean));
        }
        v.push(clean.replace("\\\"", "\"").replace("\\'", "'"));
        let mut text = unescape_u(clean);
        for _ in 0..4 {
            text = unescape_json(&text);
            v.push(text.clone());
        }
    }
    v
}

pub(super) fn b64_value(c: u8) -> Option<u32> {
    match c {
        b'A'..=b'Z' => Some((c - b'A') as u32),
        b'a'..=b'z' => Some((c - b'a') as u32 + 26),
        b'0'..=b'9' => Some((c - b'0') as u32 + 52),
        b'+' => Some(62),
        b'/' => Some(63),
        _ => None,
    }
}

/// Strict base64 (standard alphabet) of an unpadded token; `None` when invalid.
pub(super) fn b64_strict(token: &str) -> Option<Vec<u8>> {
    if token.len() % 4 == 1 {
        return None;
    }
    let mut out = Vec::new();
    let (mut acc, mut bits) = (0u32, 0);
    for c in token.bytes() {
        acc = (acc << 6) | b64_value(c)?;
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            out.push((acc >> bits) as u8);
            acc &= (1 << bits) - 1;
        }
    }
    Some(out)
}

/// `_decode_token`: try the standard alphabet, then the URL-safe one.
pub(super) fn decode_b64(token: &str) -> String {
    let bare = token.trim_end_matches('=');
    let data = b64_strict(bare).or_else(|| b64_strict(&bare.replace('-', "+").replace('_', "/")));
    lossy_no_nul(data.unwrap_or_default())
}

pub(super) fn lossy_no_nul(bytes: Vec<u8>) -> String {
    let bytes: Vec<u8> = bytes.into_iter().filter(|b| *b != 0).collect();
    String::from_utf8_lossy(&bytes).replace('\u{fffd}', "")
}
