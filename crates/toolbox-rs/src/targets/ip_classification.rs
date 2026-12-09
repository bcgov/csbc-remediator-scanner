use super::*;

pub(super) fn is_wrapped(ip: Ip) -> bool {
    let Ip::V6(v) = ip else { return false };
    let wrapped = [
        n6(&[0, 0, 0, 0, 0, 0xffff], 96), n6(&[0x2002], 16), n6(&[0x2001], 32), n6(&[0x64, 0xff9b], 96),
        n6(&[0x64, 0xff9b, 1], 48), n6(&[0xfec0], 10),
    ];
    wrapped.iter().any(|n| in6(v, *n)) || (v > 1 && v < (1u128 << 32))
}

/// Every IPv4 address that a v6 address maps or embeds.
pub(super) fn embedded_v4(ip: Ip) -> Vec<Ip> {
    let Ip::V6(v) = ip else { return Vec::new() };
    let low = Ip::V4((v & 0xffff_ffff) as u32);
    let mut found = Vec::new();
    if (v >> 32) == 0xffff {
        found.push(low);
    }
    if (v >> 112) == 0x2002 {
        found.push(Ip::V4(((v >> 80) & 0xffff_ffff) as u32));
    }
    if (v >> 96) == 0x2001_0000 {
        found.push(Ip::V4(((v >> 64) & 0xffff_ffff) as u32));
        found.push(Ip::V4((!v & 0xffff_ffff) as u32));
    }
    if in6(v, n6(&[0x64, 0xff9b], 96)) || in6(v, n6(&[0x64, 0xff9b, 1], 48)) {
        found.push(low);
    }
    if v > 1 && v < (1u128 << 32) {
        found.push(low);
    }
    found
}

#[derive(Clone, Copy, PartialEq, PartialOrd)]
pub(super) enum Class {
    Public,
    Private,
    Metadata,
}

pub(super) fn classify_ip(ip: Ip) -> Class {
    let metadata = match ip {
        Ip::V4(v) => in4(v, n4(169, 254, 0, 0, 16)) || in4(v, n4(100, 100, 100, 200, 32)) || in4(v, n4(192, 0, 0, 192, 32)),
        Ip::V6(v) => in6(v, n6(&[0xfd00, 0xec2], 32)) || in6(v, n6(&[0xfe80], 10)),
    };
    if metadata {
        return Class::Metadata;
    }
    if matches!(ip, Ip::V6(v) if in6(v, n6(&[0xfec0], 10))) {
        return Class::Private;
    }
    if ip.is_global() { Class::Public } else { Class::Private }
}

pub(super) const METADATA_NAMES: [&str; 6] = [
    "metadata", "metadata.google.internal", "instance-data", "instance-data.ec2.internal",
    "metadata.azure.com", "metadata.packet.net",
];

/// Python `str.strip("[]")`.
pub(super) fn strip_brackets(host: &str) -> &str {
    host.trim_matches(|c| c == '[' || c == ']')
}
