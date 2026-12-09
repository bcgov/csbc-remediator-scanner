use super::*;

/// The approval time: `^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?(Z|[+-]\d\d:\d\d)$` and
/// Python `datetime.fromisoformat` validity, converted to UTC.
/// `Err(true)`: the text shape is wrong. `Err(false)`: the shape is right but the time is invalid.
pub fn parse_approval_time(v: &str) -> Result<i64, bool> {
    let b = v.as_bytes();
    if b.len() < 20 || b[4] != b'-' || b[7] != b'-' || b[10] != b'T' || b[13] != b':' || b[16] != b':' {
        return Err(true);
    }
    let field = |lo: usize, hi: usize| digits(&b[lo..hi]).ok_or(true);
    let (y, mo, d) = (field(0, 4)?, field(5, 7)?, field(8, 10)?);
    let (h, mi, s) = (field(11, 13)?, field(14, 16)?, field(17, 19)?);
    let mut i = 19;
    let mut us = 0;
    if b[i] == b'.' {
        let n = b[i + 1..].iter().take_while(|x| x.is_ascii_digit()).count();
        if !(1..=6).contains(&n) {
            return Err(true);
        }
        us = digits(&b[i + 1..i + 1 + n]).ok_or(true)? * 10_i64.pow(6 - n as u32);
        i += 1 + n;
    }
    let offset = match &b[i..] {
        [b'Z'] => 0,
        [sign @ (b'+' | b'-'), rest @ ..] if rest.len() == 5 && rest[2] == b':' => {
            let (oh, om) = (digits(&rest[..2]).ok_or(true)?, digits(&rest[3..]).ok_or(true)?);
            if oh * 60 + om >= 1440 {
                return Err(false);
            }
            let minutes = oh * 60 + om;
            if *sign == b'-' { -minutes } else { minutes }
        }
        _ => return Err(true),
    };
    let local = moment(y, mo, d, h, mi, s, us).ok_or(false)?;
    let utc = local - offset * 60 * MICROS;
    if (MIN_MICROS..=MAX_MICROS).contains(&utc) { Ok(utc) } else { Err(false) }
}

/// The request clock `%Y-%m-%dT%H:%M:%SZ` as Python `strptime` reads it (1 or 2 digit fields).
pub fn parse_clock(text: &str) -> Option<i64> {
    // Python `strptime` matches the literal `T` and `Z` case-insensitively.
    let body = text.strip_suffix(['Z', 'z'])?;
    let (date, rest) = body.split_once(['T', 't'])?;
    let mut d = date.split('-');
    let (y, mo, da) = (d.next()?, d.next()?, d.next()?);
    if d.next().is_some() || y.len() != 4 {
        return None;
    }
    let mut t = rest.split(':');
    let (h, mi, s) = (t.next()?, t.next()?, t.next()?);
    if t.next().is_some() {
        return None;
    }
    let num = |x: &str| if (1..=2).contains(&x.len()) { digits(x.as_bytes()) } else { None };
    let (h, mi, s) = (num(h)?, num(mi)?, num(s)?);
    if h > 23 {
        return None;
    }
    moment(digits(y.as_bytes())?, num(mo)?, num(da)?, h, mi, s, 0)
}

pub fn now_micros() -> i64 {
    match std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH) {
        Ok(d) => (d.as_micros() as i64).min(MAX_MICROS),
        Err(_) => 0,
    }
}

/// `%Y-%m-%dT%H:%M:%SZ`
pub fn format_stamp(micros: i64) -> String {
    let secs = micros.div_euclid(MICROS);
    let (y, m, d) = civil_from_days(secs.div_euclid(86_400));
    let t = secs.rem_euclid(86_400);
    format!("{y:04}-{m:02}-{d:02}T{:02}:{:02}:{:02}Z", t / 3600, (t / 60) % 60, t % 60)
}
