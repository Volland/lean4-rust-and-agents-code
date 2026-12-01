//! Chapter 2 Rosetta strip: the store's vocabulary in Rust.
pub mod ring;
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct Triple {
    pub s: u64, // subject
    pub p: u64, // predicate
    pub o: u64, // object
}

#[derive(Debug, Default, Clone, Copy)]
pub struct Pattern {
    pub s: Option<u64>,
    pub p: Option<u64>,
    pub o: Option<u64>,
}

impl Pattern {
    pub fn matches(&self, t: &Triple) -> bool {
        self.s.is_none_or(|s| s == t.s)
            && self.p.is_none_or(|p| p == t.p)
            && self.o.is_none_or(|o| o == t.o)
    }
}

#[derive(Debug, PartialEq)]
pub enum QueryError {
    EmptyRange { lo: u64, hi: u64 },
    UnknownPredicate(u64),
}

impl fmt::Display for QueryError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            Self::EmptyRange { lo, hi } => {
                write!(f, "empty range {lo}..{hi}")
            }
            Self::UnknownPredicate(p) => {
                write!(f, "unknown predicate {p}")
            }
        }
    }
}

pub trait TripleStore {
    fn add(&mut self, t: Triple);
    fn query(&self, q: &Pattern) -> Vec<Triple>;
}

impl TripleStore for Vec<Triple> {
    fn add(&mut self, t: Triple) {
        self.push(t);
    }
    fn query(&self, q: &Pattern) -> Vec<Triple> {
        self.iter().copied().filter(|t| q.matches(t)).collect()
    }
}

pub fn count_matches<S: TripleStore>(
    q: &Pattern,
    st: &S,
) -> usize {
    st.query(q).len()
}

pub fn range_scan(
    lo: u64,
    hi: u64,
    st: &[Triple],
) -> Result<Vec<Triple>, QueryError> {
    if lo > hi {
        return Err(QueryError::EmptyRange { lo, hi });
    }
    let hits = st.iter().copied();
    Ok(hits.filter(|t| (lo..=hi).contains(&t.s)).collect())
}

pub fn count_in_range(
    lo: u64,
    hi: u64,
    st: &[Triple],
) -> Result<usize, QueryError> {
    let ts = range_scan(lo, hi, st)?;
    Ok(ts.len())
}

#[cfg(test)]
mod tests {
    use super::*;
    const ALICE: Triple = Triple { s: 1, p: 7, o: 2 };
    const BY_PRED: Pattern = Pattern {
        s: None,
        p: Some(7),
        o: None,
    };

    #[test]
    fn pattern_matching() {
        assert!(BY_PRED.matches(&ALICE));
        // The empty pattern matches every triple.
        assert!(Pattern::default().matches(&ALICE));
        let other = Pattern {
            o: Some(9),
            ..Pattern::default()
        };
        assert!(!other.matches(&ALICE));
    }

    #[test]
    fn store_and_ranges() {
        let mut st: Vec<Triple> = Vec::new();
        st.add(ALICE);
        st.add(Triple { s: 5, p: 7, o: 1 });
        assert_eq!(count_matches(&BY_PRED, &st), 2);
        assert_eq!(count_in_range(1, 3, &st), Ok(1));
        assert_eq!(
            count_in_range(5, 1, &st),
            Err(QueryError::EmptyRange { lo: 5, hi: 1 })
        );
        let e = QueryError::EmptyRange { lo: 5, hi: 1 };
        assert_eq!(e.to_string(), "empty range 5..1");
    }
}

/// Chapter 10: range scan over an index sorted by subject.
/// Returns the half-open bounds `start..stop` of the answer;
/// the bounds are the certificate a checker can verify.
pub fn scan_sorted(
    idx: &[Triple],
    lo: u64,
    hi: u64,
) -> (usize, usize) {
    let start = idx.partition_point(|t| t.s < lo);
    let stop = idx.partition_point(|t| t.s <= hi);
    (start, stop)
}

/// The same scan with the bug an agent ships: `<` for `<=`.
pub fn scan_sorted_buggy(
    idx: &[Triple],
    lo: u64,
    hi: u64,
) -> (usize, usize) {
    let start = idx.partition_point(|t| t.s < lo);
    let stop = idx.partition_point(|t| t.s < hi);
    (start, stop)
}

/// Executable statement of what the Lean checker verifies:
/// bounds in range, everything inside in range, and the
/// neighbours just outside out of range.
pub fn check_scan_cert(
    idx: &[Triple],
    lo: u64,
    hi: u64,
    (start, stop): (usize, usize),
) -> bool {
    let in_range = |t: &Triple| (lo..=hi).contains(&t.s);
    start <= stop
        && stop <= idx.len()
        && (start == 0 || idx[start - 1].s < lo)
        && (stop == idx.len() || hi < idx[stop].s)
        && (start == stop
            || (in_range(&idx[start])
                && in_range(&idx[stop - 1])))
}

#[cfg(test)]
mod cert_tests {
    use super::*;

    fn index() -> Vec<Triple> {
        [1, 3, 3, 5, 8]
            .iter()
            .map(|&s| Triple { s, p: 7, o: 0 })
            .collect()
    }

    #[test]
    fn honest_scan_passes() {
        let idx = index();
        for (lo, hi) in [(3, 5), (0, 9), (4, 4), (5, 5)] {
            let cert = scan_sorted(&idx, lo, hi);
            assert!(check_scan_cert(&idx, lo, hi, cert));
        }
    }

    #[test]
    fn off_by_one_is_rejected() {
        let idx = index();
        let cert = scan_sorted_buggy(&idx, 3, 5);
        assert_eq!(cert, (1, 3)); // drops the triple at 5
        assert!(!check_scan_cert(&idx, 3, 5, cert));
    }
}

/// Chapter 10: the obligation `check_scan_cert` does not check.
/// The local certificate proves the slice is exact *for the index*.
/// It is exact *for the store* only if the index is sorted and holds
/// the same triples as the store snapshot. This checks both, in O(n),
/// once per snapshot (not per query).
///
/// The multiset comparison uses an order-independent digest, so it is
/// probabilistic: it catches lost, duplicated or altered triples from a
/// bug (a missed insert, a bad merge), with collision probability about
/// 2^-64 per comparison. It is not a defence against an adversary who
/// can choose triples to collide; use a keyed hash or a full sort-and-
/// compare for that.
pub fn check_index_snapshot(store: &[Triple], idx: &[Triple]) -> bool {
    idx.windows(2).all(|w| w[0].s <= w[1].s)
        && SnapshotDigest::of(store) == SnapshotDigest::of(idx)
}

/// Order-independent digest of a multiset of triples. Maintained
/// incrementally on `add` (O(1)), recomputed for an index (O(n)).
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct SnapshotDigest {
    count: u64,
    sum: u64,
    sum_sq: u64,
}

impl SnapshotDigest {
    fn mix(t: &Triple) -> u64 {
        // splitmix64 over the three fields
        let mut z = t.s ^ t.p.rotate_left(21) ^ t.o.rotate_left(42);
        z = z.wrapping_add(0x9e37_79b9_7f4a_7c15);
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        z ^ (z >> 31)
    }
    pub fn add(&mut self, t: &Triple) {
        let h = Self::mix(t);
        self.count += 1;
        self.sum = self.sum.wrapping_add(h);
        self.sum_sq = self.sum_sq.wrapping_add(h.wrapping_mul(h | 1));
    }
    pub fn of(ts: &[Triple]) -> Self {
        let mut d = Self::default();
        ts.iter().for_each(|t| d.add(t));
        d
    }
}

#[cfg(test)]
mod snapshot_tests {
    use super::*;

    fn t(s: u64, o: u64) -> Triple {
        Triple { s, p: 0, o }
    }

    #[test]
    fn sorted_but_incomplete_index_fools_the_local_check() {
        let store = vec![t(1, 0), t(3, 0), t(3, 1), t(5, 0), t(8, 0)];
        // Sorted, but one triple with subject 3 was lost.
        let idx = vec![t(1, 0), t(3, 0), t(5, 0), t(8, 0)];
        let cert = scan_sorted(&idx, 3, 5);
        assert!(check_scan_cert(&idx, 3, 5, cert)); // accepted
        let answer = &idx[cert.0..cert.1];
        let truth = range_scan(3, 5, &store).unwrap();
        assert_eq!((answer.len(), truth.len()), (2, 3)); // wrong
        // The snapshot check is what catches it.
        assert!(!check_index_snapshot(&store, &idx));
    }

    #[test]
    fn honest_index_passes_the_snapshot_check() {
        let store = vec![t(5, 0), t(1, 0), t(3, 1), t(8, 0), t(3, 0)];
        let mut idx = store.clone();
        idx.sort_by_key(|t| t.s);
        assert!(check_index_snapshot(&store, &idx));
        // Unsorted, or an altered triple, is rejected.
        assert!(!check_index_snapshot(&store, &store));
        let mut bad = idx.clone();
        bad[0].o = 9;
        assert!(!check_index_snapshot(&store, &bad));
    }
}

/// Chapter 1: the midpoint of a binary search, written so it
/// cannot overflow and always makes progress.
pub fn mid(lo: usize, hi: usize) -> usize {
    lo + (hi - lo) / 2
}

/// The agent's "rounded up" midpoint. Looks harmless.
pub fn mid_agent(lo: usize, hi: usize) -> usize {
    lo + (hi - lo).div_ceil(2)
}

/// First index whose value is >= `key`, or `None` if the
/// loop runs more than `max_steps` times (it is stuck).
pub fn lower_bound(
    xs: &[u64],
    key: u64,
    midpoint: fn(usize, usize) -> usize,
    max_steps: usize,
) -> Option<usize> {
    let (mut lo, mut hi) = (0, xs.len());
    for _ in 0..max_steps {
        if lo >= hi {
            return Some(lo);
        }
        let m = midpoint(lo, hi);
        if m < xs.len() && xs[m] < key {
            lo = m + 1;
        } else {
            hi = m;
        }
    }
    None
}

/// Chapters 3 and 11: the engine behind a line protocol.
/// `add s p o` -> `ok`; `scan lo hi` -> matching triples as
/// `s:p:o` tokens on one line; errors start with `error:`.
pub struct Engine {
    log: Vec<Triple>,
    index: Vec<Triple>,
    dirty: bool,
    buggy: bool,
}

impl Engine {
    pub fn new(buggy: bool) -> Self {
        let (log, index) = (Vec::new(), Vec::new());
        Engine {
            log,
            index,
            dirty: false,
            buggy,
        }
    }

    pub fn exec(&mut self, line: &str) -> String {
        let w: Vec<&str> = line.split_whitespace().collect();
        let nums: Option<Vec<u64>> =
            w.iter().skip(1).map(|x| x.parse().ok()).collect();
        let Some(n) = nums else {
            return "error: bad number".into();
        };
        match (w.first().copied(), n.as_slice()) {
            (Some("add"), &[s, p, o]) => {
                self.log.push(Triple { s, p, o });
                self.dirty = true;
                "ok".into()
            }
            (Some("scan"), &[lo, hi]) => self.scan(lo, hi),
            _ => "error: unknown command".into(),
        }
    }

    fn scan(&mut self, lo: u64, hi: u64) -> String {
        if lo > hi {
            return "error: empty range".into();
        }
        if self.dirty {
            self.index = self.log.clone();
            self.index.sort_by_key(|t| t.s);
            // The certificate is exact for the index; this makes the
            // index stand for the log (Chapter 10). O(n), once per
            // snapshot, amortized over every scan of that snapshot.
            if !check_index_snapshot(&self.log, &self.index) {
                return "error: index integrity".into();
            }
            self.dirty = false;
        }
        let (a, b) = if self.buggy {
            scan_sorted_buggy(&self.index, lo, hi)
        } else {
            scan_sorted(&self.index, lo, hi)
        };
        let toks: Vec<String> = self.index[a..b]
            .iter()
            .map(|t| format!("{}:{}:{}", t.s, t.p, t.o))
            .collect();
        toks.join(" ")
    }
}

#[cfg(test)]
mod ch1_ch3_tests {
    use super::*;

    #[test]
    fn agent_midpoint_gets_stuck() {
        let xs = [1, 2];
        assert_eq!(lower_bound(&xs, 0, mid, 100), Some(0));
        assert_eq!(lower_bound(&xs, 0, mid_agent, 100), None);
    }

    #[test]
    fn engine_protocol() {
        let mut e = Engine::new(false);
        assert_eq!(e.exec("add 5 7 1"), "ok");
        assert_eq!(e.exec("add 1 7 2"), "ok");
        assert_eq!(e.exec("scan 1 5"), "1:7:2 5:7:1");
        assert_eq!(e.exec("scan 2 4"), "");
        assert_eq!(e.exec("scan 5 1"), "error: empty range");
        assert_eq!(e.exec("add x 1 2"), "error: bad number");
        assert_eq!(e.exec("drop 1"), "error: unknown command");
    }
}
