use super::*;

pub(super) fn patterns() -> Option<&'static Vec<Regex>> {
    static CELL: OnceLock<Option<Vec<Regex>>> = OnceLock::new();
    CELL.get_or_init(|| PATTERNS.iter().map(|p| Regex::new(p)).collect()).as_ref()
}

/// The few NFKC folds that std can do: fullwidth ASCII, ideographic space, Kelvin sign, long s.
pub(super) fn nfkc_ascii(c: char) -> char {
    match c {
        '\u{ff01}'..='\u{ff5e}' => char::from_u32(c as u32 - 0xfee0).unwrap_or(c),
        '\u{3000}' => ' ',
        '\u{212a}' => 'K',
        '\u{17f}' => 's',
        _ => c,
    }
}

/// Remove format characters (zero-width, bidi); approximates `_normalise` without full NFKC.
pub(super) fn normalise(text: &str) -> String {
    if text.is_ascii() {
        return text.to_string();
    }
    text.chars()
        .filter(|c| {
            !matches!(*c, '\u{ad}' | '\u{600}'..='\u{605}' | '\u{61c}' | '\u{6dd}' | '\u{70f}' | '\u{180e}'
                | '\u{200b}'..='\u{200f}' | '\u{2028}'..='\u{202e}' | '\u{2060}'..='\u{2064}'
                | '\u{2066}'..='\u{206f}' | '\u{feff}' | '\u{fff9}'..='\u{fffb}')
        })
        .map(nfkc_ascii)
        .collect()
}

pub(super) fn confusable(c: char) -> char {
    match c {
        'а' => 'a', 'е' => 'e', 'о' => 'o', 'р' => 'p', 'с' => 'c', 'х' => 'x',
        'і' => 'i', 'ѕ' => 's', 'т' => 't', 'к' => 'k', 'ο' => 'o', 'α' => 'a',
        'ρ' => 'p', 'τ' => 't', 'κ' => 'k', 'ε' => 'e',
        _ => c,
    }
}

pub(super) fn hex_val(b: u8) -> Option<u32> {
    (b as char).to_digit(16)
}

/// urllib.parse.unquote
pub(super) fn unquote(text: &str) -> String {
    let b = text.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' && i + 2 < b.len() {
            if let (Some(h), Some(l)) = (hex_val(b[i + 1]), hex_val(b[i + 2])) {
                out.push((h * 16 + l) as u8);
                i += 3;
                continue;
            }
        }
        out.push(b[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

/// Replace `\uXXXX` and `\xXX` with the character (invalid code points become U+FFFD).
pub(super) fn unescape_u(text: &str) -> String {
    let c: Vec<char> = text.chars().collect();
    let mut out = String::new();
    let mut i = 0;
    while i < c.len() {
        if c[i] == '\\' && i + 1 < c.len() && (c[i + 1] == 'u' || c[i + 1] == 'x') {
            let n = if c[i + 1] == 'u' { 4 } else { 2 };
            if i + 2 + n <= c.len() && c[i + 2..i + 2 + n].iter().all(|d| d.is_ascii_hexdigit()) {
                let s: String = c[i + 2..i + 2 + n].iter().collect();
                let v = u32::from_str_radix(&s, 16).unwrap_or(0xfffd);
                out.push(char::from_u32(v).unwrap_or('\u{fffd}'));
                i += 2 + n;
                continue;
            }
        }
        out.push(c[i]);
        i += 1;
    }
    out
}
