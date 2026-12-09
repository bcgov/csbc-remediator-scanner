use super::*;

impl Matcher<'_> {
    pub(super) fn tick(&self) -> bool {
        BUDGET.with(|b| {
            b.set(b.get() - 1);
            b.get() < 0
        })
    }

    fn one(&self, n: &Node, c: char) -> Option<bool> {
        let ci = self.re.ci;
        match n {
            Node::Char(x) => Some(*x == c || (ci && lower(*x) == lower(c))),
            Node::Any => Some(c != '\n'),
            Node::Set(items, neg) => {
                let hit = |x: char| items.iter().any(|i| i.has(x));
                let m = hit(c) || (ci && (hit(lower(c)) || c.to_uppercase().any(hit)));
                Some(m != *neg)
            }
            _ => None,
        }
    }

    pub(super) fn seq(&self, nodes: &[Node], pos: usize, depth: usize, k: Cont) -> bool {
        if depth > MAX_DEPTH {
            BUDGET.with(|b| b.set(-1)); // too deep: report Overflow, never a silent miss
        }
        if self.tick() {
            return false;
        }
        match nodes.split_first() {
            None => k(pos),
            Some((n, rest)) => self.node(n, pos, depth, &mut |p| self.seq(rest, p, depth, k)),
        }
    }

    pub(super) fn node(&self, n: &Node, pos: usize, depth: usize, k: Cont) -> bool {
        let t = self.t;
        match n {
            Node::Char(_) | Node::Any | Node::Set(..) => {
                pos < t.len() && self.one(n, t[pos]) == Some(true) && k(pos + 1)
            }
            Node::Alt(branches) => {
                for b in branches {
                    if self.seq(b, pos, depth + 1, k) {
                        return true;
                    }
                }
                false
            }
            Node::Rep(inner, min, max, lazy) => {
                if self.one(inner, 'a').is_some() {
                    let mut count = 0;
                    while count < *max && pos + count < t.len() && self.one(inner, t[pos + count]) == Some(true) {
                        count += 1;
                    }
                    if count < *min {
                        return false;
                    }
                    if *lazy {
                        (*min..=count).any(|c| !self.tick() && k(pos + c))
                    } else {
                        (*min..=count).rev().any(|c| !self.tick() && k(pos + c))
                    }
                } else {
                    self.rep(inner, (*min, *max, *lazy), 0, pos, depth, k)
                }
            }
            Node::Ahead(seq, neg) => {
                let hit = self.seq(seq, pos, depth + 1, &mut |_| true);
                hit != *neg && k(pos)
            }
            Node::Behind(inner, neg) => {
                let hit = pos > 0 && self.one(inner, t[pos - 1]) == Some(true);
                hit != *neg && k(pos)
            }
            Node::Bol => (pos == 0 || (self.re.ml && t[pos - 1] == '\n')) && k(pos),
            Node::Eol => (pos == t.len() || (self.re.ml && t[pos] == '\n')) && k(pos),
            Node::WordB => {
                let before = pos > 0 && word(t[pos - 1]);
                let after = pos < t.len() && word(t[pos]);
                before != after && k(pos)
            }
        }
    }
}
