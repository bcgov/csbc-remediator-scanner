pub const SUBCOMMAND_CHECK: &str = "check";
pub const FLAG_LAYER: &str = "--layer";
pub const FLAG_FILE: &str = "--file";
pub const FLAG_ROOT: &str = "--root";
pub const FLAG_MANIFEST: &str = "--manifest";
pub const FLAG_READ_LOG: &str = "--read-log";
const FLAG_COUNT: usize = 5;

#[derive(Clone, Debug)]
pub struct Args {
    pub layer: String,
    pub file: String,
    pub root: String,
    pub manifest: String,
    pub read_log: String,
}

/// `argv` excludes the program name.
pub fn parse(argv: &[String]) -> Result<Args, String> {
    let mut it = argv.iter();
    match it.next() {
        Some(cmd) if cmd == SUBCOMMAND_CHECK => {}
        _ => return Err("expected subcommand 'check'".to_string()),
    }
    let mut slots: [Option<String>; FLAG_COUNT] = Default::default();
    let flags = [FLAG_LAYER, FLAG_FILE, FLAG_ROOT, FLAG_MANIFEST, FLAG_READ_LOG];
    while let Some(flag) = it.next() {
        let idx = flags
            .iter()
            .position(|f| f == flag)
            .ok_or_else(|| format!("unknown flag {}", flag))?;
        if slots[idx].is_some() {
            return Err(format!("repeated flag {}", flag));
        }
        let value = it
            .next()
            .ok_or_else(|| format!("missing value for {}", flag))?;
        slots[idx] = Some(value.clone());
    }
    let mut get = |i: usize| {
        slots[i]
            .take()
            .ok_or_else(|| format!("missing flag {}", flags[i]))
    };
    Ok(Args {
        layer: get(0)?,
        file: get(1)?,
        root: get(2)?,
        manifest: get(3)?,
        read_log: get(4)?,
    })
}
