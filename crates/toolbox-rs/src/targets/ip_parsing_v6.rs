use super::*;

pub(super) fn hextet(p: &str) -> Option<u128> {
    if p.is_empty() || p.len() > 4 || !p.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    u128::from_str_radix(p, 16).ok()
}

/// Python `IPv6Address._ip_int_from_string` (no scope id: `%` is never in a validated host).
pub(super) fn parse_v6(s: &str) -> Option<u128> {
    if s.is_empty() || s.len() > 45 {
        return None;
    }
    let mut parts: Vec<String> = s.split(':').map(str::to_string).collect();
    if parts.len() < 3 {
        return None;
    }
    if parts[parts.len() - 1].contains('.') {
        let v4 = parse_v4(&parts.pop()?)?;
        parts.push(format!("{:x}", v4 >> 16));
        parts.push(format!("{:x}", v4 & 0xffff));
    }
    if parts.len() > 9 {
        return None;
    }
    let n = parts.len();
    let mut skip = None;
    for (i, part) in parts.iter().enumerate().take(n - 1).skip(1) {
        if part.is_empty() {
            if skip.is_some() {
                return None;
            }
            skip = Some(i);
        }
    }
    let (hi, lo, skipped);
    if let Some(sk) = skip {
        let (mut h, mut l) = (sk, n - sk - 1);
        if parts[0].is_empty() {
            h -= 1;
            if h != 0 {
                return None;
            }
        }
        if parts[n - 1].is_empty() {
            l -= 1;
            if l != 0 {
                return None;
            }
        }
        if h + l > 7 {
            return None;
        }
        (hi, lo, skipped) = (h, l, 8 - (h + l));
    } else {
        if n != 8 || parts[0].is_empty() || parts[n - 1].is_empty() {
            return None;
        }
        (hi, lo, skipped) = (n, 0, 0);
    }
    let mut v: u128 = 0;
    for p in &parts[..hi] {
        v = (v << 16) | hextet(p)?;
    }
    if hi > 0 {
        v <<= 16 * skipped;
    }
    for p in &parts[n - lo..] {
        v = (v << 16) | hextet(p)?;
    }
    Some(v)
}

/// Python `ipaddress.ip_address(text)`, or None.
pub fn parse_ip(text: &str) -> Option<Ip> {
    if let Some(v) = parse_v4(text) {
        return Some(Ip::V4(v));
    }
    parse_v6(text).map(Ip::V6)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unspecified_ipv6_is_parsed_then_rejected_as_a_target() {
        assert!(matches!(parse_ip("::"), Some(Ip::V6(0))));
        assert!(validate_host("::", true).is_err());
    }

    #[test]
    fn compressed_ipv6_and_invalid_forms_are_handled() {
        assert!(matches!(parse_ip("::1"), Some(Ip::V6(1))));
        assert!(matches!(parse_ip("2001:db8::"), Some(Ip::V6(v)) if v == 0x20010db8_u128 << 96));
        assert!(matches!(parse_ip("::ffff:192.0.2.1"), Some(Ip::V6(v)) if v == 0xffffc0000201_u128));
        assert!(validate_host("::ffff:192.0.2.1", true).is_err());
        assert!(parse_ip(":::").is_none());
    }
}
