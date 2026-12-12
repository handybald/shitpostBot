---
schema_version: 1
id: BOT-021
title: Implement MFluxImageProvider for local Apple-Silicon image generation (DEC-037)
project: shitpost-bot
type: feature
status: done
priority: high
risk: low
assigned_role: developer
dependencies:
- BOT-018
- BOT-020
created_at: '2026-12-02T22:19:43Z'
updated_at: '2026-12-06T15:55:36Z'
branch: feature/BOT-021-implement-mfluximageprovider-for-local
run_id: RUN-0076
milestone: null
integration: merged
revisions:
- n: 1
  run: RUN-0076
  of: RUN-0069
  feedback: 'Merge gate failed on a flaky test: tests/unit/test_mflux_provider.py::test_timeout_and_bad_outputs
    uses timeout_sec=0.2 for EVERY case (line 374), so under load the fake-mflux process
    for the corrupt-PNG case times out before writing and raises MFluxExecutionError
    instead of AssetValidationError. Use the short timeout (e.g. 0.5s with time.sleep(5)
    in the fake) only for the timeout case and a generous one (e.g. 30s) for the bad-output
    cases. Change only the test; run the full test suite twice to confirm it is stable.'
  by: local:ratatosk
  at: '2026-12-06T13:20:09+00:00'
providers: {}
path_grants: []
---

# Objective

Add a local MFluxImageProvider implementing AssetProvider to generate deterministic 9:16 still-image scene assets on Apple Silicon into paths.asset_root with prompt/seed sidecar metadata.

# Context

Per DEC-037, mflux runs locally on whichever Mac invokes it (e.g., MacBook Air M5) and writes into the configured asset_root; remote invocation is deferred to a later provider. Default model/quantize choice is tracked in product_decisions.

Category: incomplete (confirmed)

Evidence:
- .projectos/management/Decisions/DEC-037-how-should-the-two-mac-setup-images-generated-on-t.md:14-38 — mflux runs locally on invoking Mac and writes to asset_root
- .projectos/management/Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md:18-32 — local Apple-Silicon generation required
- config/config.yaml:1-178 — no assets.mflux.* section currently present

Open product decision(s) to settle before implementation:
- (answered in DEC-043) Which default mflux model, quantization, and step count should config/config.yaml specify for MFluxImageProvider?

_Source: `pos backlog` proposal shitpost-bot-20261202T221336Z.json._

# Scope

Create src/assets/mflux_provider.py and register it in src/assets/registry.py; add assets.mflux.* config keys (model, quantize, steps, width, height, output_subdir) in config/config.yaml; invoke mflux strictly via subprocess argv list (never shell=True) resolved via src/utils/executables.py; write deterministic sidecar JSON (prompt, negative_prompt, seed, model, quantize, output_path, plan_id, scene_id); raise actionable errors for missing executable or missing local model weights; unit tests using a fake executable script in tmp_path.

# Out of Scope

Remote SSH/HTTP invocation between Macs (deferred by DEC-037), installing mflux weights automatically, or real-device smoke run (T15).

# Requirements

- Which default mflux model, quantization, and step count should config/config.yaml specify for MFluxImageProvider? → **Default to FLUX.1-schnell at 4-bit quantization (4 steps) for fast execution and 16 GB compatibility, with config overrides for dev/8-bit on M5** (DEC-043)

# Acceptance Criteria

- [ ] Fake-executable unit test verifies exact subprocess argv list (no shell=True), output file placement inside asset_root, and deterministic sidecar JSON fields (prompt, seed, model, output_path, plan_id, scene_id)
- [ ] Unit tests verify missing mflux binary, missing model weights, and non-zero subprocess exit codes raise actionable errors naming the relevant config keys
- [ ] python -m pytest -q tests/unit/test_mflux_provider.py exits 0 with zero network calls

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

Run `RUN-0076` (revision) — **completed** at 2026-12-06T15:55:12+00:00.

- implementation (codex): success — Corrected the flaky test timeout; both full-suite runs passed all 400 tests.
- Branch: `feature/BOT-021-implement-mfluximageprovider-for-local`
- Agent calls: 1; repair iterations: 0; review rejections: 0

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
