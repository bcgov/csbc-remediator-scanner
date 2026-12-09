//! JSON value that keeps duplicate keys and key order, so the gate can refuse
//! duplicates like Python's `object_pairs_hook`. Non-finite numbers do not parse.

use serde::de::{Deserialize, Deserializer, MapAccess, SeqAccess, Visitor};
use std::fmt;

mod json_value;
mod json_value_methods;

pub use json_value::*;
