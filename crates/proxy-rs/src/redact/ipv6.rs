use super::*;

/// Scans for the Python pattern
/// `(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?:\.\d{1,3}){0,3}(?![0-9A-Fa-f:])`,
/// validating each candidate with `Ipv6Addr`'s parser (which also rejects the
/// bare `"::"` match, same as the Python `_valid_ip` special case).
pub(super) fn has_valid_ipv6(text: &str) -> bool {
    let chars: Vec<char> = text.chars().collect();
    let n = chars.len();
    let mut i = 0usize;
    while i < n {
        if i > 0 && is_hex_or_colon(chars[i - 1]) {
            i += 1;
            continue;
        }
        if let Some(end) = match_ipv6_at(&chars, i, n) {
            let candidate: String = chars[i..end].iter().collect();
            if candidate != "::" && candidate.parse::<Ipv6Addr>().is_ok() {
                return true;
            }
            i = end;
            continue;
        }
        i += 1;
    }
    false
}

/// A maximal hex/colon run (needing at least 2 colons, matching the `{2,7}`
/// repeated "group:" structure), optionally extended by up to 3 embedded
/// `.ddd` groups. If the trailing lookahead fails with the dotted suffix
/// attached, falls back to the plain hex/colon run without it (a one-step
/// backtrack covering the common embedded-IPv4 forms without re-implementing
/// full regex backtracking).
pub(super) fn match_ipv6_at(chars: &[char], start: usize, n: usize) -> Option<usize> {
    let mut pos = start;
    while pos < n && is_hex_or_colon(chars[pos]) {
        pos += 1;
    }
    if pos == start {
        return None;
    }
    let hex_colon_end = pos;
    let colon_count = chars[start..hex_colon_end].iter().filter(|&&c| c == ':').count();
    if colon_count < 2 {
        return None;
    }
    let mut end = hex_colon_end;
    let mut groups = 0;
    while groups < 3 && end < n && chars[end] == '.' {
        let dstart = end + 1;
        let mut p = dstart;
        while p < n && chars[p].is_ascii_digit() && (p - dstart) < 3 {
            p += 1;
        }
        if p == dstart {
            break;
        }
        end = p;
        groups += 1;
    }
    let lookahead_ok = |e: usize| e >= n || !is_hex_or_colon(chars[e]);
    if lookahead_ok(end) {
        return Some(end);
    }
    if end != hex_colon_end && lookahead_ok(hex_colon_end) {
        return Some(hex_colon_end);
    }
    None
}
