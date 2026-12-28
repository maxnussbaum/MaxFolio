#![no_main]

use libfuzzer_sys::fuzz_target;
use maxfolio_domain::{RulePackFormat, parse_rule_pack};

fuzz_target!(|data: &[u8]| {
    let Some((&selector, rest)) = data.split_first() else {
        return;
    };
    let Ok(raw) = std::str::from_utf8(rest) else {
        return;
    };
    let format = if selector & 1 == 0 {
        RulePackFormat::Toml
    } else {
        RulePackFormat::Json
    };
    if let Ok(first) = parse_rule_pack(raw, format)
        && let Ok(second) = parse_rule_pack(raw, format)
    {
        assert_eq!(first, second, "parse_rule_pack must be deterministic");
        assert_eq!(
            first.content_hash, second.content_hash,
            "rule pack content hash must be deterministic"
        );
    }
});
