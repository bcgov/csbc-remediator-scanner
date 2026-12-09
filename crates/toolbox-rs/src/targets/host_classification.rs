use super::*;

/// 'metadata', 'private' or 'public' from the text of a host.
pub fn classify_host(host: &str) -> &'static str {
    let class = if let Some(ip) = parse_ip(strip_brackets(host)) {
        let mut worst = classify_ip(ip);
        for v4 in embedded_v4(ip) {
            worst = if classify_ip(v4) > worst { classify_ip(v4) } else { worst };
        }
        if is_wrapped(ip) && worst < Class::Private {
            worst = Class::Private;
        }
        worst
    } else {
        let name = host.to_lowercase();
        let internal = [".test", ".invalid", ".localhost", ".internal", ".local", ".lan", ".home.arpa"];
        if METADATA_NAMES.contains(&name.as_str()) {
            Class::Metadata
        } else if !name.contains('.') || name == "localhost" || internal.iter().any(|s| name.ends_with(s)) {
            Class::Private
        } else {
            Class::Public
        }
    };
    match class {
        Class::Public => "public",
        Class::Private => "private",
        Class::Metadata => "metadata",
    }
}

pub fn is_bare_name(host: &str) -> bool {
    parse_ip(strip_brackets(host)).is_none() && !host.contains('.')
}

pub fn is_lab_host(host: &str) -> bool {
    if let Some(ip) = parse_ip(strip_brackets(host)) {
        return ip.is_loopback() && !is_wrapped(ip);
    }
    let name = host.to_lowercase();
    name == "localhost" || name.ends_with(".localhost") || name.ends_with(".test") || name.ends_with(".invalid")
}

pub const PORT_ERROR: &str = "port: must be an integer from 1 to 65535";

/// `parse_port` for an integer value.
pub fn parse_port_int(n: i128) -> R<i64> {
    if (1..=65535).contains(&n) { Ok(n as i64) } else { Err(argv_err(PORT_ERROR)) }
}

/// `parse_port` for a text value: only `[1-9][0-9]{0,4}` is a port.
pub fn parse_port_str(s: &str) -> R<i64> {
    if fullmatch("[1-9][0-9]{0,4}", s) {
        parse_port_int(s.parse::<i128>().map_err(|_| argv_err(PORT_ERROR))?)
    } else {
        Err(argv_err(PORT_ERROR))
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct Url {
    pub scheme: String,
    pub host: String,
    pub port: i64,
    pub path: String,
}

pub(super) const URL_SHAPE: &str = "url: not a plain http or https URL (no user info, fragment or odd characters)";
