use super::*;

/// Maximal runs of `[A-Za-z0-9+/_-]` of at least 24 characters (`_BASE64.findall`).
pub(super) fn base64_tokens(text: &str) -> Vec<&str> {
    let ok = |c: char| c.is_ascii_alphanumeric() || "+/_-".contains(c);
    text.split(|c: char| !ok(c)).filter(|t| t.len() >= 24).collect()
}

/// Even-length runs of at least 32 hex digits, not touching other hex digits (`_HEX`).
pub(super) fn hex_tokens(text: &str) -> Vec<&str> {
    text.split(|c: char| !c.is_ascii_hexdigit()).filter(|t| t.len() >= 32 && t.len() % 2 == 0).collect()
}

pub(super) fn decode_hex(token: &str) -> String {
    let b = token.as_bytes();
    let bytes = b.chunks(2).filter_map(|p| Some((hex_val(p[0])? * 16 + hex_val(p[1])?) as u8)).collect();
    lossy_no_nul(bytes)
}

/// True on a hit, and also when a pattern cannot run to the end (fail closed).
pub(super) fn hit(text: &str, regexes: &[Regex]) -> bool {
    let chars: Vec<char> = text.chars().collect();
    regexes.iter().any(|r| r.search(&chars) != Outcome::NoMatch)
}

pub fn looks_secret(text: &str) -> bool {
    let Some(regexes) = patterns() else { return true };
    let clean = normalise(text);
    let mut seen = HashSet::new();
    for variant in variants(&clean) {
        if !seen.insert(variant.clone()) {
            continue;
        }
        if hit(&variant, regexes) {
            return true;
        }
        for token in base64_tokens(&variant) {
            let decoded = decode_b64(token);
            if !decoded.is_empty() && hit(&decoded, regexes) {
                return true;
            }
        }
        for token in hex_tokens(&variant) {
            let decoded = decode_hex(token);
            if !decoded.is_empty() && hit(&decoded, regexes) {
                return true;
            }
        }
    }
    false
}
