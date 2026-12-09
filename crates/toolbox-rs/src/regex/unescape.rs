use super::*;

pub(super) fn unescape(e: char) -> char {
    match e {
        'n' => '\n',
        't' => '\t',
        'r' => '\r',
        'f' => '\x0c',
        'v' => '\x0b',
        _ => e,
    }
}

impl Regex {
    /// Compile a pattern; `None` when the syntax is outside the supported subset.
    pub fn new(pattern: &str) -> Option<Regex> {
        let (mut ci, mut ml) = (false, false);
        let mut rest = pattern;
        if let Some(tail) = rest.strip_prefix("(?") {
            let flags: String = tail.chars().take_while(|c| c.is_ascii_alphabetic()).collect();
            if !flags.is_empty() && tail[flags.len()..].starts_with(')') {
                ci = flags.contains('i');
                ml = flags.contains('m');
                rest = &tail[flags.len() + 1..];
            }
        }
        let mut p = Parser { s: rest.chars().collect(), i: 0 };
        let branches = p.alt()?;
        if p.i != p.s.len() {
            return None;
        }
        Some(Regex { nodes: vec![Node::Alt(branches)], ci, ml })
    }

    /// Python `re.search`.
    pub fn search(&self, text: &[char]) -> Outcome {
        let m = Matcher { re: self, t: text };
        for start in 0..=text.len() {
            if m.seq(&self.nodes, start, 0, &mut |_| true) {
                return Outcome::Match;
            }
            if BUDGET.with(Cell::get) < 0 {
                return Outcome::Overflow;
            }
        }
        if BUDGET.with(Cell::get) < 0 {
            Outcome::Overflow
        } else {
            Outcome::NoMatch
        }
    }

    /// Python `re.fullmatch`.
    pub fn full(&self, text: &[char]) -> Outcome {
        let m = Matcher { re: self, t: text };
        let n = text.len();
        if m.seq(&self.nodes, 0, 0, &mut |p| p == n) {
            Outcome::Match
        } else if BUDGET.with(Cell::get) < 0 {
            Outcome::Overflow
        } else {
            Outcome::NoMatch
        }
    }
}

/// `re.fullmatch(pattern, text)`; a bad pattern or an overflow is "no match" (fail closed).
pub fn fullmatch(pattern: &str, text: &str) -> bool {
    let chars: Vec<char> = text.chars().collect();
    Regex::new(pattern).is_some_and(|r| r.full(&chars) == Outcome::Match)
}

pub(super) struct Matcher<'a> {
    pub(super) re: &'a Regex,
    pub(super) t: &'a [char],
}

pub(super) type Cont<'k> = &'k mut dyn FnMut(usize) -> bool;
