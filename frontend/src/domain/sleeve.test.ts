import { describe, expect, it } from "vitest";

import fixture from "../../../tests/fixtures/sleeves_and_decisions.json";
import {
  EXECUTION_MODES,
  isNonLiveMode,
  isValidContentHash,
  validateDecisionEnvelopeSummary,
} from "./sleeve";

describe("M01d sleeve and decision domain validators", () => {
  it("lists all 10 execution modes and marks live modes accurately", () => {
    expect(EXECUTION_MODES).toHaveLength(10);
    expect(isNonLiveMode("disabled")).toBe(true);
    expect(isNonLiveMode("local_simulation")).toBe(true);
    expect(isNonLiveMode("broker_paper")).toBe(true);
    expect(isNonLiveMode("live_shadow")).toBe(true);
    expect(isNonLiveMode("recommendation_only")).toBe(false);
    expect(isNonLiveMode("approval_live")).toBe(false);
    expect(isNonLiveMode("automated_live")).toBe(false);
  });

  it("validates lowercase SHA-256 content hashes", () => {
    expect(isValidContentHash(fixture.dsl_hash)).toBe(true);
    expect(isValidContentHash(fixture.dsl_hash.toUpperCase())).toBe(false);
    expect(isValidContentHash("short")).toBe(false);
  });

  it("accepts valid do-nothing decision fixture and rejects empty explanation", () => {
    const ok = validateDecisionEnvelopeSummary(fixture.do_nothing_envelope);
    expect(ok.ok).toBe(true);

    const bad = validateDecisionEnvelopeSummary({
      ...fixture.do_nothing_envelope,
      decision: {
        kind: "do_nothing",
        reason_code: "within_drift_band",
        explanation: "   ",
      },
    });
    expect(bad.ok).toBe(false);

    const badReason = validateDecisionEnvelopeSummary({
      ...fixture.do_nothing_envelope,
      decision: {
        kind: "do_nothing",
        reason_code: "not_a_real_reason",
        explanation: "valid text",
      },
    });
    expect(badReason.ok).toBe(false);

    const dupTargets = validateDecisionEnvelopeSummary({
      ...fixture.do_nothing_envelope,
      decision: {
        kind: "proposed_rebalance",
        max_turnover_bps: 1000,
        targets: [
          { symbol: "SYNTH_A", target_weight: { value: "0.5000", scale: 4 } },
          { symbol: "SYNTH_A", target_weight: { value: "0.5000", scale: 4 } },
        ],
      },
    });
    expect(dupTargets.ok).toBe(false);

    const badSchema = validateDecisionEnvelopeSummary({
      ...fixture.do_nothing_envelope,
      schema_version: "2.0.0",
    });
    expect(badSchema.ok).toBe(false);
  });
});
