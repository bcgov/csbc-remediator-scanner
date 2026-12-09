use super::*;

impl Matcher<'_> {
    pub(super) fn rep(&self, inner: &Node, bounds: (usize, usize, bool), count: usize, pos: usize, depth: usize, k: Cont) -> bool {
        if self.tick() {
            return false;
        }
        let (min, _, lazy) = bounds;
        let done = count >= min;
        if lazy && done && k(pos) {
            return true;
        }
        if self.rep_more(inner, bounds, count, pos, depth, k) {
            return true;
        }
        !lazy && done && k(pos)
    }

    fn rep_more(&self, inner: &Node, bounds: (usize, usize, bool), count: usize, pos: usize, depth: usize, k: Cont) -> bool {
        if count >= bounds.1 {
            return false;
        }
        self.node(inner, pos, depth + 1, &mut |p| p > pos && self.rep(inner, bounds, count + 1, p, depth + 1, k))
    }
}
