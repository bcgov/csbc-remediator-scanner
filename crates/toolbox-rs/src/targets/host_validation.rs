use super::*;

/// `ip.compressed` for a v6 address.
pub(super) fn compressed(v: u128) -> String {
    let h: Vec<u16> = (0..8).map(|i| (v >> (112 - 16 * i)) as u16).collect();
    let (mut best_start, mut best_len, mut start, mut len) = (0, 0, 0, 0);
    for (i, x) in h.iter().enumerate() {
        if *x == 0 {
            if len == 0 {
                start = i;
            }
            len += 1;
            if len > best_len {
                best_len = len;
                best_start = start;
            }
        } else {
            len = 0;
        }
    }
    let hex = |s: &[u16]| s.iter().map(|x| format!("{x:x}")).collect::<Vec<_>>().join(":");
    if best_len > 1 {
        format!("{}::{}", hex(&h[..best_start]), hex(&h[best_start + best_len..]))
    } else {
        hex(&h)
    }
}

pub(super) fn is_hex_label(label: &str) -> bool {
    label.len() >= 2 && (label.starts_with("0x") || label.starts_with("0X")) && label[2..].bytes().all(|b| b.is_ascii_hexdigit())
}

/// Returns (kind, normalised host). Port of `validate_host`.
pub fn validate_host(value: &str, allow_ipv6: bool) -> R<(&'static str, String)> {
    let count = value.chars().count();
    if value.is_empty() || count > 253 {
        return Err(argv_err("target: must be one host name or address"));
    }
    if value.starts_with('-') {
        return Err(argv_err("target: a leading dash is not allowed"));
    }
    if !value.chars().all(|c| c.is_ascii_alphanumeric() || ".:[]-".contains(c)) {
        return Err(argv_err("target: characters outside a single host are not allowed"));
    }
    let bare = if value.starts_with('[') && value.ends_with(']') && value.len() >= 2 { &value[1..value.len() - 1] } else { value };
    if bare.contains(':') {
        let ip = match parse_ip(bare) {
            Some(Ip::V6(v)) if allow_ipv6 => Ip::V6(v),
            _ => return Err(argv_err("target: not a single supported host")),
        };
        refuse_special(ip)?;
        if is_wrapped(ip) {
            return Err(argv_err("target: an IPv6 form that maps or embeds an IPv4 address, or a site-local form, is not allowed"));
        }
        let Ip::V6(v) = ip else { return Err(argv_err("target: not a single supported host")) };
        return Ok(("ipv6", compressed(v)));
    }
    if value.contains('[') || value.contains(']') {
        return Err(argv_err("target: not a single host"));
    }
    let labels: Vec<&str> = value.split('.').collect();
    if labels.iter().all(|l| (!l.is_empty() && l.bytes().all(|b| b.is_ascii_digit())) || is_hex_label(l)) {
        let ip = match parse_ip(value) {
            Some(Ip::V4(v)) if !labels.iter().any(|p| p.len() > 1 && p.starts_with('0')) => Ip::V4(v),
            _ => return Err(argv_err("target: ambiguous or invalid address form")),
        };
        refuse_special(ip)?;
        let Ip::V4(v) = ip else { return Err(argv_err("target: ambiguous or invalid address form")) };
        return Ok(("ipv4", format!("{}.{}.{}.{}", v >> 24, (v >> 16) & 255, (v >> 8) & 255, v & 255)));
    }
    let label = "^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$";
    if labels.iter().any(|l| !fullmatch(label, l)) {
        return Err(argv_err("target: not a valid host name"));
    }
    let last = labels[labels.len() - 1];
    if !last.chars().any(|c| c.is_ascii_alphabetic()) || is_hex_label(last) {
        return Err(argv_err("target: ambiguous host name"));
    }
    Ok(("name", value.to_lowercase()))
}

pub(super) fn refuse_special(ip: Ip) -> R<()> {
    if ip.is_unspecified() || ip.is_multicast() || ip.is_reserved() || ip == Ip::V4(0xffff_ffff) {
        return Err(argv_err("target: not a single unicast host"));
    }
    Ok(())
}
