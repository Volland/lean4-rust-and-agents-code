//! Chapter 12: the store's bounded write buffer. Safe Rust,
//! no traits, no closures: the shape Aeneas translates well.

pub struct Ring {
    buf: Vec<u64>,
    head: usize,
    len: usize,
}

impl Ring {
    /// A ring that holds up to `cap` values. `cap` must be > 0.
    pub fn new(cap: usize) -> Ring {
        assert!(cap > 0);
        Ring {
            buf: vec![0; cap],
            head: 0,
            len: 0,
        }
    }

    pub fn len(&self) -> usize {
        self.len
    }

    pub fn is_empty(&self) -> bool {
        self.len == 0
    }

    /// Appends `x`. Returns `false`, and changes nothing,
    /// if the ring is full.
    pub fn push(&mut self, x: u64) -> bool {
        let cap = self.buf.len();
        if self.len == cap {
            return false;
        }
        let tail = (self.head + self.len) % cap;
        self.buf[tail] = x;
        self.len += 1;
        true
    }

    /// Removes and returns the oldest value, if any.
    pub fn pop(&mut self) -> Option<u64> {
        if self.len == 0 {
            return None;
        }
        let x = self.buf[self.head];
        self.head = (self.head + 1) % self.buf.len();
        self.len -= 1;
        Some(x)
    }

    /// The agent's "faster" pop: a bit mask instead of `%`.
    /// Correct only when the capacity is a power of two.
    pub fn pop_masked(&mut self) -> Option<u64> {
        if self.len == 0 {
            return None;
        }
        let x = self.buf[self.head];
        self.head = (self.head + 1) & (self.buf.len() - 1);
        self.len -= 1;
        Some(x)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;
    use std::collections::VecDeque;

    #[test]
    fn masked_pop_breaks_fifo_at_capacity_3() {
        let mut ring = Ring::new(3);
        for x in [1, 2, 3] {
            assert!(ring.push(x));
        }
        assert_eq!(ring.pop_masked(), Some(1));
        // FIFO says 2. With cap 3 the mask is 0b10, so the
        // head goes from slot 1 back to slot 0: 1 again.
        assert_eq!(ring.pop_masked(), Some(1));
    }

    #[test]
    fn masked_pop_is_fine_at_capacity_4() {
        let mut ring = Ring::new(4);
        for x in [1, 2, 3, 4] {
            assert!(ring.push(x));
        }
        for x in [1, 2, 3, 4] {
            assert_eq!(ring.pop_masked(), Some(x));
        }
    }

    #[derive(Debug, Clone)]
    enum Op {
        Push(u64),
        Pop,
    }

    fn op() -> impl Strategy<Value = Op> {
        prop_oneof![(0..9u64).prop_map(Op::Push), Just(Op::Pop)]
    }

    proptest! {
        /// The ring behaves like a bounded FIFO queue.
        #[test]
        fn ring_is_a_bounded_queue(
            cap in 1..5usize,
            ops in prop::collection::vec(op(), 0..40),
        ) {
            let mut ring = Ring::new(cap);
            let mut model: VecDeque<u64> = VecDeque::new();
            for op in ops {
                match op {
                    Op::Push(x) => {
                        let fits = model.len() < cap;
                        if fits {
                            model.push_back(x);
                        }
                        prop_assert_eq!(ring.push(x), fits);
                    }
                    Op::Pop => {
                        let want = model.pop_front();
                        prop_assert_eq!(ring.pop(), want);
                    }
                }
                prop_assert_eq!(ring.len(), model.len());
            }
        }
    }
}

/// Chapter 12: bounded model checking with Kani (`cargo kani`).
/// Every capacity from 1 to 4 and every pair of values.
#[cfg(kani)]
mod kani_proofs {
    use super::*;

    #[kani::proof]
    #[kani::unwind(6)]
    fn ring_is_fifo_up_to_cap_4() {
        let cap: usize = kani::any();
        kani::assume(cap >= 1 && cap <= 4);
        let mut r = Ring::new(cap);
        let (a, b): (u64, u64) = (kani::any(), kani::any());
        let pushed = r.push(a) as usize + r.push(b) as usize;
        if pushed == 2 {
            assert_eq!(r.pop(), Some(a));
            assert_eq!(r.pop(), Some(b));
        }
    }

    /// The same property for the agent's bit-mask pop.
    /// Expected to FAIL (at capacity 3): `cargo kani --harness
    /// masked_ring_is_fifo_up_to_cap_4` prints the trace.
    #[kani::proof]
    #[kani::unwind(6)]
    fn masked_ring_is_fifo_up_to_cap_4() {
        let cap: usize = kani::any();
        kani::assume(cap >= 1 && cap <= 4);
        let mut r = Ring::new(cap);
        let (a, b): (u64, u64) = (kani::any(), kani::any());
        let pushed = r.push(a) as usize + r.push(b) as usize;
        if pushed == 2 {
            assert_eq!(r.pop_masked(), Some(a));
            assert_eq!(r.pop_masked(), Some(b));
        }
    }
}
