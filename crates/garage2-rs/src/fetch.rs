//! One bounded HTTP/1.1 request per call over plain TCP, with a shared request budget.
use crate::methods;
use crate::wire::{loc_path, observe, BODY_LIMIT};
use serde_json::Value;
use std::io::{Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::time::{Duration, Instant};

const TIMEOUT: Duration = Duration::from_secs(5);

/// Err(()) means transport failure, timeout, budget exhaustion or a refused request.
pub struct Net {
    pub host: String,
    pub port: u16,
    pub pinned: String,
    pub routes: Vec<String>,
    pub methods: Vec<String>,
    pub used: i64,
    pub budget: i64,
    pub deadline: Instant,
    pub origin: Option<String>,
}

impl Net {
    pub fn loc(&self, location: &str) -> Option<String> {
        loc_path(location, &self.host, self.port, &self.pinned)
    }

    /// Send exactly one request; the counter is incremented before sending.
    pub fn get(&mut self, method: &str, path: &str) -> Result<Value, ()> {
        let allowed = methods::allowed(&self.methods, method) && self.routes.iter().any(|r| r == path);
        if !allowed || self.used >= self.budget || Instant::now() >= self.deadline {
            return Err(());
        }
        self.used += 1;
        let addr = (self.host.as_str(), self.port).to_socket_addrs().map_err(|_| ())?.next().ok_or(())?;
        let mut s = TcpStream::connect_timeout(&addr, TIMEOUT).map_err(|_| ())?;
        let left = self.deadline.saturating_duration_since(Instant::now()).min(TIMEOUT);
        s.set_read_timeout(Some(left)).map_err(|_| ())?;
        s.set_write_timeout(Some(left)).map_err(|_| ())?;
        let host = if self.port == 80 { self.pinned.clone() } else { format!("{}:{}", self.pinned, self.port) };
        let length = if methods::WRITE.contains(&method) { "Content-Length: 0\r\n" } else { "" };
        let origin = self.origin.as_ref().map_or(String::new(), |o| format!("Origin: {o}\r\n"));
        // The app login (runtime/zap_access.py): one header line, never stored or printed here.
        let auth = std::env::var("GARAGE2_AUTH_HEADER").ok().filter(|v| !v.is_empty() && !v.contains('\r') && !v.contains('\n'));
        let auth = auth.map_or(String::new(), |v| format!("Authorization: {v}\r\n"));
        let req = format!(
            "{method} {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: garage2\r\n{auth}{origin}{length}Connection: close\r\n\r\n"
        );
        s.write_all(req.as_bytes()).map_err(|_| ())?;
        let (mut raw, mut buf) = (Vec::new(), [0u8; 8192]);
        while raw.len() < 2 * BODY_LIMIT {
            if Instant::now() >= self.deadline {
                return Err(());
            }
            match s.read(&mut buf) {
                Ok(0) => break,
                Ok(n) => raw.extend_from_slice(buf.get(..n).ok_or(())?),
                Err(_) => return Err(()),
            }
        }
        observe(&raw, method == "HEAD").ok_or(())
    }

    /// Like follow, with an Origin header (an approved probe origin) on every hop.
    pub fn follow_as(&mut self, origin: Option<&str>, method: &str, path: &str, hops: i64) -> Result<(Value, String), ()> {
        self.origin = origin.map(String::from);
        let r = self.follow(method, path, hops);
        self.origin = None;
        r
    }

    /// Follow up to `hops` redirects, only to Locations that are exact approved routes.
    pub fn follow(&mut self, method: &str, path: &str, hops: i64) -> Result<(Value, String), ()> {
        let hops = if crate::methods::WRITE.contains(&method) { 0 } else { hops };
        let (mut cur, mut n) = (path.to_string(), 0);
        loop {
            let obs = self.get(method, &cur)?;
            let is_3xx = obs["status"].as_i64().map_or(false, |s| (300..400).contains(&s));
            let next = obs["location"].as_str().and_then(|l| self.loc(l));
            match next {
                Some(t) if is_3xx && n < hops && self.routes.contains(&t) => {
                    cur = t;
                    n += 1;
                }
                _ => return Ok((obs, cur)),
            }
        }
    }
}
