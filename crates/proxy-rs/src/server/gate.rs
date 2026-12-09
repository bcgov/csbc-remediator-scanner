use super::*;

impl Shared {
    pub fn new(records_file: File, max_requests: Option<usize>, max_records: u64) -> Self {
        Shared {
            seq: AtomicU64::new(0),
            recorded: AtomicU64::new(0),
            recording_failed: AtomicBool::new(false),
            records_file: Mutex::new(records_file),
            record_slots: AtomicU64::new(0),
            max_records,
            admitted: AtomicUsize::new(0),
            max_requests,
        }
    }

    /// Atomically claim one request slot; false once the budget is spent.
    fn try_admit(&self) -> bool {
        let Some(max) = self.max_requests else { return true };
        self.admitted
            .try_update(Ordering::SeqCst, Ordering::SeqCst, |n| (n < max).then_some(n + 1))
            .is_ok()
    }

    pub(super) fn reserve_record(&self) -> Option<RecordSlot<'_>> {
        self.record_slots
            .try_update(Ordering::SeqCst, Ordering::SeqCst, |n| {
                if n < self.max_records { Some(n + 1) } else { None }
            })
            .ok()?;
        Some(RecordSlot { shared: self, used: false })
    }
}

pub(super) struct RecordSlot<'a> {
    shared: &'a Shared,
    used: bool,
}

impl RecordSlot<'_> {
    pub(super) fn next_seq(&mut self) -> u64 {
        self.used = true;
        self.shared.seq.fetch_add(1, Ordering::SeqCst) + 1
    }
}

impl Drop for RecordSlot<'_> {
    fn drop(&mut self) {
        if !self.used {
            self.shared.record_slots.fetch_sub(1, Ordering::SeqCst);
        }
    }
}

fn allow_header(cfg: &ProxyConfig) -> String {
    format!("Allow: {}\r\n", cfg.allowed_methods.join(", "))
}

/// Request budget, then the configured method allowlist (all six methods by default). Runs before the Host
/// check and any upstream connection. Returns false after replying with a
/// recorded refusal (429 or 405).
pub(super) fn admit(
    shared: &Shared,
    cfg: &ProxyConfig,
    method: &str,
    path: &str,
    headers: &[(String, String)],
    writer: &mut TcpStream,
    slot: &mut RecordSlot<'_>,
) -> bool {
    let (status, extra, body) = if !shared.try_admit() {
        (429, String::new(), "refused: request budget exhausted")
    } else if !cfg.allowed_methods.iter().any(|m| m == method) {
        (405, allow_header(cfg), "refused: method not allowed")
    } else {
        return true;
    };
    let seq = slot.next_seq();
    write_record_line(shared, record_exchange(seq, now_ts(), method, path, headers, b"", status, &[], b"", cfg.max_body_bytes));
    let head = format!(
        "HTTP/1.1 {status} {}\r\n{extra}Content-Length: {}\r\nConnection: close\r\n\r\n",
        status_text(status),
        body.len()
    );
    let _ = writer.write_all(head.as_bytes());
    let _ = writer.write_all(body.as_bytes());
    let _ = writer.flush();
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unused_reservation_is_released_but_used_reservation_is_not() {
        let file = File::open(std::env::current_exe().unwrap()).unwrap();
        let shared = Shared::new(file, None, 1);
        let slot = shared.reserve_record().unwrap();
        assert!(shared.reserve_record().is_none());
        drop(slot);
        let mut slot = shared.reserve_record().unwrap();
        assert_eq!(slot.next_seq(), 1);
        drop(slot);
        assert!(shared.reserve_record().is_none());
    }

    #[test]
    fn concurrent_reservations_cannot_exceed_limit() {
        let file = File::open(std::env::current_exe().unwrap()).unwrap();
        let shared = std::sync::Arc::new(Shared::new(file, None, 3));
        let barrier = std::sync::Arc::new(std::sync::Barrier::new(16));
        let mut threads = Vec::new();
        for _ in 0..16 {
            let shared = std::sync::Arc::clone(&shared);
            let barrier = std::sync::Arc::clone(&barrier);
            threads.push(std::thread::spawn(move || {
                let slot = shared.reserve_record();
                barrier.wait();
                slot.is_some()
            }));
        }
        let admitted = threads.into_iter().map(|thread| thread.join().unwrap()).filter(|admitted| *admitted).count();
        assert_eq!(admitted, 3);
    }
}
