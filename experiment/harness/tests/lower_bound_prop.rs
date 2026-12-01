//! Workflow B: property test for `lower_bound` with the honest `mid`.
//! Oracle: the standard library's `partition_point`, i.e. the first index
//! whose value is >= key. Written before any experiment run.
use proptest::prelude::*;
use store::{lower_bound, mid};

proptest! {
    #![proptest_config(ProptestConfig {
        cases: 256,
        failure_persistence: None,
        ..ProptestConfig::default()
    })]
    #[test]
    fn lower_bound_matches_partition_point(
        mut xs in prop::collection::vec(0..10u64, 0..12),
        key in 0..12u64,
    ) {
        xs.sort_unstable();
        let want = xs.partition_point(|&x| x < key);
        prop_assert_eq!(lower_bound(&xs, key, mid, 100), Some(want));
    }
}
