use super::*;

impl Parser {
    pub(super) fn peek(&self) -> Option<char> {
        self.s.get(self.i).copied()
    }
    pub(super) fn eat(&mut self, lit: &str) -> bool {
        let want: Vec<char> = lit.chars().collect();
        if self.s[self.i..].starts_with(&want) {
            self.i += want.len();
            true
        } else {
            false
        }
    }
    pub(super) fn alt(&mut self) -> Option<Vec<Vec<Node>>> {
        let mut branches = vec![self.seq()?];
        while self.peek() == Some('|') {
            self.i += 1;
            branches.push(self.seq()?);
        }
        Some(branches)
    }
    pub(super) fn seq(&mut self) -> Option<Vec<Node>> {
        let mut nodes = Vec::new();
        while let Some(c) = self.peek() {
            if c == '|' || c == ')' {
                break;
            }
            let atom = self.atom()?;
            nodes.push(self.quantify(atom));
        }
        Some(nodes)
    }
    fn number(&mut self) -> Option<usize> {
        let start = self.i;
        while self.peek().is_some_and(|c| c.is_ascii_digit()) {
            self.i += 1;
        }
        self.s[start..self.i].iter().collect::<String>().parse().ok()
    }
    fn quantify(&mut self, atom: Node) -> Node {
        let (min, max) = match self.peek() {
            Some('*') => (0, usize::MAX),
            Some('+') => (1, usize::MAX),
            Some('?') => (0, 1),
            Some('{') => {
                let save = self.i;
                self.i += 1;
                let lo = self.number();
                let bounds = if self.peek() == Some('}') {
                    lo.map(|n| (n, n))
                } else if self.peek() == Some(',') {
                    self.i += 1;
                    let hi = self.number();
                    if self.peek() == Some('}') {
                        Some((lo.unwrap_or(0), hi.unwrap_or(usize::MAX)))
                    } else {
                        None
                    }
                } else {
                    None
                };
                match bounds {
                    Some(b) => b,
                    None => {
                        self.i = save;
                        return atom;
                    }
                }
            }
            _ => return atom,
        };
        self.i += 1;
        let lazy = self.peek() == Some('?');
        if lazy {
            self.i += 1;
        }
        Node::Rep(Box::new(atom), min, max, lazy)
    }
    pub(super) fn escape_item(&mut self, e: char) -> Item {
        match e {
            's' => Item::Space,
            'S' => Item::NotSpace,
            'w' => Item::Word,
            'd' => Item::Digit,
            _ => Item::Range(unescape(e), unescape(e)),
        }
    }
}
