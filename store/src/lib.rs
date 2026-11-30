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
