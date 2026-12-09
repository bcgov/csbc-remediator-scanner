use super::*;

impl Ip {
    fn mapped(self) -> Option<Ip> {
        match self {
            Ip::V6(v) if (v >> 32) == 0xffff => Some(Ip::V4((v & 0xffff_ffff) as u32)),
            _ => None,
        }
    }
    fn is_private(self) -> bool {
        match self {
            Ip::V4(v) => {
                v4_private().iter().any(|n| in4(v, *n))
                    && !in4(v, n4(192, 0, 0, 9, 32))
                    && !in4(v, n4(192, 0, 0, 10, 32))
            }
            Ip::V6(v) => match self.mapped() {
                Some(m) => m.is_private(),
                None => v6_private().iter().any(|n| in6(v, *n)) && !v6_private_exceptions().iter().any(|n| in6(v, *n)),
            },
        }
    }
    pub(super) fn is_global(self) -> bool {
        match self {
            Ip::V4(v) => !in4(v, n4(100, 64, 0, 0, 10)) && !self.is_private(),
            Ip::V6(_) => match self.mapped() {
                Some(m) => m.is_global(),
                None => !self.is_private(),
            },
        }
    }
    pub(super) fn is_reserved(self) -> bool {
        match self {
            Ip::V4(v) => in4(v, n4(240, 0, 0, 0, 4)),
            Ip::V6(v) => match self.mapped() {
                Some(m) => m.is_reserved(),
                None => v6_reserved().iter().any(|n| in6(v, *n)),
            },
        }
    }
    pub(super) fn is_multicast(self) -> bool {
        match self {
            Ip::V4(v) => in4(v, n4(224, 0, 0, 0, 4)),
            Ip::V6(v) => match self.mapped() {
                Some(m) => m.is_multicast(),
                None => in6(v, n6(&[0xff00], 8)),
            },
        }
    }
    pub(super) fn is_unspecified(self) -> bool {
        match self {
            Ip::V4(v) => v == 0,
            Ip::V6(v) => match self.mapped() {
                Some(m) => m.is_unspecified(),
                None => v == 0,
            },
        }
    }
    pub(super) fn is_loopback(self) -> bool {
        match self {
            Ip::V4(v) => in4(v, n4(127, 0, 0, 0, 8)),
            Ip::V6(v) => match self.mapped() {
                Some(m) => m.is_loopback(),
                None => v == 1,
            },
        }
    }
}

pub(super) fn parse_v4(s: &str) -> Option<u32> {
    let parts: Vec<&str> = s.split('.').collect();
    if parts.len() != 4 {
        return None;
    }
    let mut v: u32 = 0;
    for p in parts {
        if p.is_empty() || !p.bytes().all(|b| b.is_ascii_digit()) || p.len() > 3 || (p != "0" && p.starts_with('0')) {
            return None;
        }
        let n: u32 = p.parse().ok()?;
        if n > 255 {
            return None;
        }
        v = (v << 8) | n;
    }
    Some(v)
}
