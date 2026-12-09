//! UTC time handling without a date crate. A moment is microseconds since the Unix epoch.


mod calendar_math;
mod approval_time;

use calendar_math::*;
pub use approval_time::*;
