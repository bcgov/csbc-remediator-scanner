use std::sync::atomic::{AtomicBool, Ordering};

pub(crate) static SHUTDOWN_REQUESTED: AtomicBool = AtomicBool::new(false);

extern "C" fn on_sigint(_signum: i32) {
    SHUTDOWN_REQUESTED.store(true, Ordering::SeqCst);
}

const SIGINT: i32 = 2;

extern "C" {
    fn signal(signum: i32, handler: extern "C" fn(i32)) -> usize;
}

pub(crate) fn install_sigint_handler() {
    unsafe {
        signal(SIGINT, on_sigint);
    }
}
