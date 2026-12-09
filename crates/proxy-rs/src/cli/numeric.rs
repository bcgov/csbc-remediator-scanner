use std::str::FromStr;

/// Parse a numeric flag value; `what` completes "<flag> must be ...".
pub(super) fn num<T: FromStr>(flag: &str, v: &str, what: &str) -> Result<T, String> {
    v.parse().map_err(|_| format!("{flag} must be {what}, got {v:?}"))
}

/// Parse a strictly positive integer flag value (zero is rejected).
pub(super) fn positive<T: FromStr + Default + PartialEq>(flag: &str, v: &str) -> Result<T, String> {
    let n: T = num(flag, v, "a positive integer")?;
    if n == T::default() {
        return Err(format!("{flag} must be a positive integer"));
    }
    Ok(n)
}
