/// True for a `CONNECT` method or a request target that is not plain
/// origin-form (doesn't start with `/`) — an absolute-URI or `*` target.
/// Such a request is out of scope for this proxy and is refused before any
/// other validation, exactly like `tools/toolbox/proxy.py`'s `_handle`.
pub fn is_out_of_scope(method: &str, target: &str) -> bool {
    method.eq_ignore_ascii_case("CONNECT") || !target.starts_with('/')
}

/// Does the client's `Host` header name the one pinned `(target_host,
/// target_port)`? Port defaults to 80 when the header omits it.
pub fn host_matches(host_header: &str, target_host: &str, target_port: u16) -> bool {
    if host_header.is_empty() {
        return false;
    }
    let (host, port) = match host_header.split_once(':') {
        Some((h, p)) => (h, p),
        None => (host_header, ""),
    };
    let port_num: u16 = if port.is_empty() {
        80
    } else {
        match port.parse() {
            Ok(n) => n,
            Err(_) => return false,
        }
    };
    host.eq_ignore_ascii_case(target_host) && port_num == target_port
}
