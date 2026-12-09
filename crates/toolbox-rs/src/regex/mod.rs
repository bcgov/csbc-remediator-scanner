//! A small backtracking regex engine: the subset of Python `re` that the gate
//! patterns use (classes, groups, alternation, bounded repeats, lazy repeats,
//! lookahead, single-character lookbehind, `\b`, `(?i)`, `(?m)`).
//! std only. A step budget makes a runaway pattern fail closed (the caller
//! treats `Overflow` as a hit).

use std::cell::Cell;

mod budget;
mod parser;
mod parser_atoms;
mod unescape;
mod matcher;
mod matcher_repeat;

pub use budget::*;
pub use unescape::*;
