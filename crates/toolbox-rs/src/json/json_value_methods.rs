use super::*;

impl J {
    pub fn parse(text: &str) -> Result<J, String> {
        serde_json::from_str::<J>(text).map_err(|e| e.to_string())
    }

    pub fn get(&self, key: &str) -> Option<&J> {
        match self {
            J::Obj(pairs) => pairs.iter().find(|(k, _)| k == key).map(|(_, v)| v),
            _ => None,
        }
    }

    pub fn as_str(&self) -> Option<&str> {
        match self {
            J::Str(s) => Some(s),
            _ => None,
        }
    }

    /// Python `type(v) is int`: a JSON integer, never a bool or a float.
    pub fn as_int(&self) -> Option<i128> {
        match self {
            J::Int(n) => Some(*n),
            _ => None,
        }
    }

    pub fn keys(&self) -> Vec<&str> {
        match self {
            J::Obj(pairs) => pairs.iter().map(|(k, _)| k.as_str()).collect(),
            _ => Vec::new(),
        }
    }

    /// True when any object inside holds the same key twice.
    pub fn has_dup_keys(&self) -> bool {
        match self {
            J::Obj(pairs) => {
                let mut seen = std::collections::HashSet::new();
                for (k, v) in pairs {
                    if !seen.insert(k.as_str()) || v.has_dup_keys() {
                        return true;
                    }
                }
                false
            }
            J::Arr(items) => items.iter().any(J::has_dup_keys),
            _ => false,
        }
    }
}

impl J {
    /// Size of the compact JSON text (stands in for the approval file size).
    pub fn compact_len(&self) -> usize {
        serde_json::to_vec(&self.to_value()).map_or(usize::MAX, |v| v.len())
    }

    pub fn to_value(&self) -> serde_json::Value {
        match self {
            J::Null => serde_json::Value::Null,
            J::Bool(b) => serde_json::Value::Bool(*b),
            J::Int(n) => i64::try_from(*n).map_or(serde_json::Value::Null, serde_json::Value::from),
            J::Num(f) => serde_json::Number::from_f64(*f).map_or(serde_json::Value::Null, serde_json::Value::Number),
            J::Str(s) => serde_json::Value::String(s.clone()),
            J::Arr(items) => serde_json::Value::Array(items.iter().map(J::to_value).collect()),
            J::Obj(pairs) => serde_json::Value::Object(pairs.iter().map(|(k, v)| (k.clone(), v.to_value())).collect()),
        }
    }
}
