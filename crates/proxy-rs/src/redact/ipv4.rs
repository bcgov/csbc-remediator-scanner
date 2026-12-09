use super::*;

/// True if `text` contains an IPv4 literal, an IPv6 literal, or a host name
/// ending in a well-known "internal" suffix (`.internal`, `.local`,
/// `.localhost`, `.corp`, `.lan`, `.home`, `.intranet`, `.private`).
///
/// Ports `holds_address` / `_valid_ip` / `_IPV4_TEXT` / `_IPV6_TEXT` /
/// `_INTERNAL_NAME` from `tools/toolbox/evidence.py`. The Python regexes use
/// lookbehind/lookahead assertions that the `regex`-free std engine used here
/// does not need, since the same boundary checks ("not preceded/followed by
/// a digit/hex-digit/colon/letter") are simple to apply by hand while
/// scanning; see the three `has_valid_*` / `has_internal_name` helpers below.
/// Candidate literals are validated with `std::net`'s own IPv4/IPv6 parsers
/// rather than a hand-rolled octet-range check, which is also stricter about
/// rejecting ambiguous leading-zero octets, matching modern `ipaddress`
/// behavior.
pub fn holds_address(text: &str) -> bool {
    has_valid_ipv4(text) || has_valid_ipv6(text) || has_internal_name(text)
}

pub(super) fn is_digit(c: char) -> bool {
    c.is_ascii_digit()
}

pub(super) fn is_hex_or_colon(c: char) -> bool {
    c.is_ascii_hexdigit() || c == ':'
}

/// Scans for the Python pattern `(?<![0-9.])(?:\d{1,3}\.){3}\d{1,3}(?![0-9])`,
/// validating each candidate with `Ipv4Addr`'s parser.
pub(super) fn has_valid_ipv4(text: &str) -> bool {
    let chars: Vec<char> = text.chars().collect();
    let n = chars.len();
    let mut i = 0usize;
    while i < n {
        if i > 0 && (is_digit(chars[i - 1]) || chars[i - 1] == '.') {
            i += 1;
            continue;
        }
        if let Some(end) = match_ipv4_at(&chars, i) {
            let candidate: String = chars[i..end].iter().collect();
            if candidate.parse::<Ipv4Addr>().is_ok() {
                return true;
            }
            i = end;
            continue;
        }
        i += 1;
    }
    false
}

/// Attempts a match of `(?:\d{1,3}\.){3}\d{1,3}` anchored at `start`. Each of
/// the first three groups needs a literal `.` immediately after 1-3 digits;
/// the last group is just a 1-3 digit run (the `(?![0-9])` lookahead is then
/// automatically satisfied, since a maximal digit run by definition is not
/// followed by another digit).
pub(super) fn match_ipv4_at(chars: &[char], start: usize) -> Option<usize> {
    let n = chars.len();
    let mut pos = start;
    for _ in 0..3 {
        let group_start = pos;
        let mut run_end = group_start;
        while run_end < n && is_digit(chars[run_end]) {
            run_end += 1;
        }
        let run = run_end - group_start;
        if run == 0 {
            return None;
        }
        let cap = run.min(3);
        let mut chosen = None;
        for l in (1..=cap).rev() {
            if group_start + l < n && chars[group_start + l] == '.' {
                chosen = Some(l);
                break;
            }
        }
        pos = group_start + chosen? + 1;
    }
    let group_start = pos;
    let mut run_end = group_start;
    while run_end < n && is_digit(chars[run_end]) {
        run_end += 1;
    }
    let run = run_end - group_start;
    if run == 0 || run > 3 {
        return None;
    }
    Some(run_end)
}
