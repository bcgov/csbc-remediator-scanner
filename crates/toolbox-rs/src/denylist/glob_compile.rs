pub(super) fn glob(entry: &str) -> bool {
    entry.contains(['*', '?', '['])
}

/// One compiled `fnmatch` item.
pub(super) enum G {
    Star,
    Any,
    Lit(char),
    Set(Vec<(char, char)>, bool),
}

pub(super) fn compile(pat: &[char]) -> Vec<G> {
    let mut out = Vec::new();
    let mut i = 0;
    while i < pat.len() {
        match pat[i] {
            '*' => {
                if !matches!(out.last(), Some(G::Star)) {
                    out.push(G::Star);
                }
            }
            '?' => out.push(G::Any),
            '[' => {
                let mut j = i + 1;
                if j < pat.len() && pat[j] == '!' {
                    j += 1;
                }
                if j < pat.len() && pat[j] == ']' {
                    j += 1;
                }
                while j < pat.len() && pat[j] != ']' {
                    j += 1;
                }
                if j >= pat.len() {
                    out.push(G::Lit('['));
                } else {
                    let neg = pat[i + 1] == '!';
                    let body = &pat[i + 1 + usize::from(neg)..j];
                    let mut ranges = Vec::new();
                    let mut k = 0;
                    while k < body.len() {
                        if k + 2 < body.len() && body[k + 1] == '-' {
                            ranges.push((body[k], body[k + 2]));
                            k += 3;
                        } else {
                            ranges.push((body[k], body[k]));
                            k += 1;
                        }
                    }
                    out.push(G::Set(ranges, neg));
                    i = j;
                }
            }
            c => out.push(G::Lit(c)),
        }
        i += 1;
    }
    out
}

pub(super) fn item_ok(g: &G, c: char) -> bool {
    match g {
        G::Any => true,
        G::Lit(x) => *x == c,
        G::Set(r, neg) => r.iter().any(|(a, b)| *a <= c && c <= *b) != *neg,
        G::Star => false,
    }
}
