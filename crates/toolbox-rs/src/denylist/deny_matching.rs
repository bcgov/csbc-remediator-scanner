use super::*;

/// Python `fnmatch.fnmatchcase(name, pattern)`.
pub(super) fn fnmatchcase(name: &str, pattern: &str) -> bool {
    let items = compile(&pattern.chars().collect::<Vec<_>>());
    let t: Vec<char> = name.chars().collect();
    let (mut p, mut s) = (0, 0);
    let mut back: Option<(usize, usize)> = None;
    while s < t.len() {
        if p < items.len() && matches!(items[p], G::Star) {
            back = Some((p, s));
            p += 1;
        } else if p < items.len() && item_ok(&items[p], t[s]) {
            p += 1;
            s += 1;
        } else if let Some((bp, bs)) = back {
            back = Some((bp, bs + 1));
            p = bp + 1;
            s = bs + 1;
        } else {
            return false;
        }
    }
    items[p..].iter().all(|g| matches!(g, G::Star))
}

/// `-sS`-style cluster of two or more letters (`^-[A-Za-z]{2,}$`).
pub(super) fn single_dash_letters(token: &str) -> bool {
    token.len() >= 3 && token.starts_with('-') && token[1..].bytes().all(|b| b.is_ascii_alphabetic())
}

/// The matching deny entry, or None.
pub fn matches_deny(token: &str, deny_list: &[String], template_literal: bool) -> Option<String> {
    if !token.starts_with('-') {
        return None;
    }
    let name = token.split('=').next().unwrap_or(token);
    for entry in deny_list {
        if entry == "*" {
            return Some(entry.clone());
        }
        if glob(entry) {
            if fnmatchcase(token, entry) || fnmatchcase(name, entry) {
                return Some(entry.clone());
            }
            continue;
        }
        if token == entry || name == entry {
            return Some(entry.clone());
        }
    }
    if template_literal {
        return None;
    }
    for entry in deny_list {
        if glob(entry) || !entry.starts_with('-') || entry.starts_with("--") {
            continue;
        }
        if token.starts_with(entry.as_str()) {
            return Some(entry.clone());
        }
        let mut chars = entry.chars();
        if entry.chars().count() == 2 && single_dash_letters(token) && chars.nth(1).is_some_and(|c| token[1..].contains(c)) {
            return Some(entry.clone());
        }
    }
    None
}

/// The first denied token as (index, entry).
pub fn first_denied(argv: &[String], deny_list: &[String], literals: &[String]) -> Option<(usize, String)> {
    for (i, token) in argv.iter().enumerate() {
        if let Some(entry) = matches_deny(token, deny_list, literals.contains(token)) {
            return Some((i, entry));
        }
    }
    None
}
