use super::*;

thread_local! {
    pub(super) static BUDGET: Cell<i64> = const { Cell::new(400_000_000) };
}

pub(super) const MAX_DEPTH: usize = 200_000;

#[derive(Debug, PartialEq)]
pub enum Outcome {
    Match,
    NoMatch,
    Overflow,
}

#[derive(Debug)]
pub(super) enum Item {
    Range(char, char),
    Space,
    NotSpace,
    Word,
    Digit,
}

#[derive(Debug)]
pub(super) enum Node {
    Char(char),
    Any,
    Set(Vec<Item>, bool),
    Alt(Vec<Vec<Node>>),
    Rep(Box<Node>, usize, usize, bool),
    Ahead(Vec<Node>, bool),
    Behind(Box<Node>, bool),
    Bol,
    Eol,
    WordB,
}

#[derive(Debug)]
pub struct Regex {
    pub(super) nodes: Vec<Node>,
    pub(super) ci: bool,
    pub(super) ml: bool,
}

pub(super) fn py_space(c: char) -> bool {
    c.is_whitespace() || ('\x1c'..='\x1f').contains(&c)
}

pub(super) fn word(c: char) -> bool {
    c.is_alphanumeric() || c == '_'
}

pub(super) fn lower(c: char) -> char {
    match c {
        '\u{212a}' => 'k',
        '\u{17f}' => 's',
        _ => c.to_lowercase().next().unwrap_or(c),
    }
}

impl Item {
    pub(super) fn has(&self, c: char) -> bool {
        match self {
            Item::Range(a, b) => *a <= c && c <= *b,
            Item::Space => py_space(c),
            Item::NotSpace => !py_space(c),
            Item::Word => word(c),
            Item::Digit => c.is_ascii_digit() || (!c.is_ascii() && c.is_numeric()),
        }
    }
}

pub(super) struct Parser {
    pub(super) s: Vec<char>,
    pub(super) i: usize,
}
