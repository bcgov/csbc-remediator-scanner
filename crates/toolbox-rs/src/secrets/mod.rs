//! `looks_secret` from tools/run_report.py: the credential scan applied to every
//! string of an approval. Same pattern text, same decoded variants (percent,
//! backslash escapes, base64, hex). Known gap: no NFKC normalisation (std has none).

use crate::regex::{Outcome, Regex};
use crate::secret_patterns::PATTERNS;
use std::collections::HashSet;
use std::sync::OnceLock;

mod pattern_normalise;
mod encoded_variants;
mod token_scan;

use pattern_normalise::*;
use encoded_variants::*;
pub use token_scan::*;
