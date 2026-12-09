use super::*;

impl Parser {
    pub(super) fn atom(&mut self) -> Option<Node> {
        let c = self.peek()?;
        self.i += 1;
        match c {
            '(' => {
                let node = if self.eat("?:") {
                    Node::Alt(self.alt()?)
                } else if self.eat("?=") {
                    Node::Ahead(vec![Node::Alt(self.alt()?)], false)
                } else if self.eat("?!") {
                    Node::Ahead(vec![Node::Alt(self.alt()?)], true)
                } else if self.eat("?<!") {
                    let inner = self.atom()?;
                    Node::Behind(Box::new(inner), true)
                } else {
                    Node::Alt(self.alt()?)
                };
                if self.peek() != Some(')') {
                    return None;
                }
                self.i += 1;
                Some(node)
            }
            '[' => self.class(),
            '\\' => {
                let e = self.peek()?;
                self.i += 1;
                Some(match e {
                    'b' => Node::WordB,
                    's' | 'S' | 'w' | 'd' => Node::Set(vec![self.escape_item(e)], false),
                    _ => Node::Char(unescape(e)),
                })
            }
            '^' => Some(Node::Bol),
            '$' => Some(Node::Eol),
            '.' => Some(Node::Any),
            _ => Some(Node::Char(c)),
        }
    }
    fn class(&mut self) -> Option<Node> {
        let neg = self.peek() == Some('^');
        if neg {
            self.i += 1;
        }
        let mut items = Vec::new();
        let mut first = true;
        loop {
            let c = self.peek()?;
            self.i += 1;
            if c == ']' && !first {
                break;
            }
            first = false;
            let lo = if c == '\\' {
                let e = self.peek()?;
                self.i += 1;
                if matches!(e, 's' | 'S' | 'w' | 'd') {
                    items.push(self.escape_item(e));
                    continue;
                }
                unescape(e)
            } else {
                c
            };
            if self.peek() == Some('-') && self.s.get(self.i + 1).is_some_and(|n| *n != ']') {
                self.i += 1;
                let mut hi = self.peek()?;
                self.i += 1;
                if hi == '\\' {
                    hi = unescape(self.peek()?);
                    self.i += 1;
                }
                items.push(Item::Range(lo, hi));
            } else {
                items.push(Item::Range(lo, lo));
            }
        }
        Some(Node::Set(items, neg))
    }
}
