#[derive(Clone, Copy, PartialEq)]
pub enum Ip {
    V4(u32),
    V6(u128),
}

pub(super) type Net4 = (u32, u8);

pub(super) type Net6 = (u128, u8);

pub(super) fn n4(a: u32, b: u32, c: u32, d: u32, prefix: u8) -> Net4 {
    ((a << 24) | (b << 16) | (c << 8) | d, prefix)
}

/// A v6 network from its leading hextets, for example `n6(&[0x2001, 0xdb8], 32)`.
pub(super) fn n6(hextets: &[u16], prefix: u8) -> Net6 {
    let mut v: u128 = 0;
    for (i, h) in hextets.iter().enumerate() {
        v |= (*h as u128) << (112 - 16 * i);
    }
    (v, prefix)
}

pub(super) fn in4(ip: u32, (net, p): Net4) -> bool {
    p == 0 || (ip >> (32 - p)) == (net >> (32 - p))
}

pub(super) fn in6(ip: u128, (net, p): Net6) -> bool {
    p == 0 || (ip >> (128 - p)) == (net >> (128 - p))
}

pub(super) fn v4_private() -> [Net4; 14] {
    [
        n4(0, 0, 0, 0, 8), n4(10, 0, 0, 0, 8), n4(127, 0, 0, 0, 8), n4(169, 254, 0, 0, 16),
        n4(172, 16, 0, 0, 12), n4(192, 0, 0, 0, 24), n4(192, 0, 0, 170, 31), n4(192, 0, 2, 0, 24),
        n4(192, 168, 0, 0, 16), n4(198, 18, 0, 0, 15), n4(198, 51, 100, 0, 24), n4(203, 0, 113, 0, 24),
        n4(240, 0, 0, 0, 4), n4(255, 255, 255, 255, 32),
    ]
}

pub(super) fn v6_private() -> [Net6; 11] {
    [
        n6(&[0, 0, 0, 0, 0, 0, 0, 1], 128), n6(&[], 128), n6(&[0, 0, 0, 0, 0, 0xffff], 96),
        n6(&[0x64, 0xff9b, 1], 48), n6(&[0x100], 64), n6(&[0x2001], 23), n6(&[0x2001, 0xdb8], 32),
        n6(&[0x2002], 16), n6(&[0x3fff], 20), n6(&[0xfc00], 7), n6(&[0xfe80], 10),
    ]
}

pub(super) fn v6_private_exceptions() -> [Net6; 6] {
    [
        n6(&[0x2001, 1, 0, 0, 0, 0, 0, 1], 128), n6(&[0x2001, 1, 0, 0, 0, 0, 0, 2], 128),
        n6(&[0x2001, 3], 32), n6(&[0x2001, 4, 0x112], 48), n6(&[0x2001, 0x20], 28), n6(&[0x2001, 0x30], 28),
    ]
}

pub(super) fn v6_reserved() -> [Net6; 15] {
    [
        n6(&[], 8), n6(&[0x100], 8), n6(&[0x200], 7), n6(&[0x400], 6), n6(&[0x800], 5), n6(&[0x1000], 4),
        n6(&[0x4000], 3), n6(&[0x6000], 3), n6(&[0x8000], 3), n6(&[0xa000], 3), n6(&[0xc000], 3),
        n6(&[0xe000], 4), n6(&[0xf000], 5), n6(&[0xf800], 6), n6(&[0xfe00], 9),
    ]
}
