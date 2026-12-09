/// Host-name suffixes that mark an internal/non-routable name. Same list as
/// `_INTERNAL_NAME` in `tools/toolbox/evidence.py`.
pub(super) const INTERNAL_SUFFIXES: &[&str] = &[
    "internal", "localhost", "intranet", "private", "local", "corp", "lan", "home",
];

/// Scans for the Python pattern
/// `(?i)(?<![A-Za-z0-9-])(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+(?:internal|local|localhost|corp|lan|home|intranet|private)(?![A-Za-z0-9-])`.
/// ASCII-only case-insensitivity (matches the realistic hostname alphabet;
/// the Python `(?i)` flag's full-Unicode case folding is not reproduced,
/// which is an accepted narrowing for this lab tool).
pub(super) fn has_internal_name(text: &str) -> bool {
    let lc: Vec<char> = text.chars().map(|c| c.to_ascii_lowercase()).collect();
    let n = lc.len();
    let is_boundary = |c: char| c.is_ascii_alphanumeric() || c == '-';
    let is_edge = |c: char| c.is_ascii_alphanumeric() || c == '_';
    let is_mid = |c: char| is_edge(c) || c == '-';

    for i in 0..n {
        if i > 0 && is_boundary(lc[i - 1]) {
            continue;
        }
        // Collect the position right after each dot of every valid
        // `label.` group starting at i, in order (1 group, 2 groups, ...).
        let mut group_ends: Vec<usize> = Vec::new();
        let mut pos = i;
        loop {
            if pos >= n || !is_edge(lc[pos]) {
                break;
            }
            let label_start = pos;
            let mut run_end = label_start;
            while run_end < n && is_mid(lc[run_end]) {
                run_end += 1;
            }
            let len = run_end - label_start;
            let valid_label = len == 1 || (len <= 63 && is_edge(lc[run_end - 1]));
            if !valid_label || run_end >= n || lc[run_end] != '.' {
                break;
            }
            pos = run_end + 1;
            group_ends.push(pos);
        }
        // Greedy "+": try the longest run of label groups first, then back
        // off, same order the regex engine's backtracking would try.
        for &gend in group_ends.iter().rev() {
            for suffix in INTERNAL_SUFFIXES {
                let slen = suffix.len();
                if gend + slen <= n
                    && lc[gend..gend + slen].iter().collect::<String>() == *suffix
                    && (gend + slen >= n || !is_boundary(lc[gend + slen]))
                {
                    return true;
                }
            }
        }
    }
    false
}
