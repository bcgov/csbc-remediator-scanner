//! Flag deny list matching for argv lists (port of denylist.py).


mod glob_compile;
mod deny_matching;

use glob_compile::*;
pub use deny_matching::*;
