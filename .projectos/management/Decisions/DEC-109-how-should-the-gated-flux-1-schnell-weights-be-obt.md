---
id: DEC-109
type: decision
status: accepted
project: shitpost-bot
task: BOT-029
run: RUN-0089
decided_at: '2026-12-12T20:26:08+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-109: How should the gated FLUX.1-schnell weights be obtained so BOT-029 can continue?

## Context

DEC-043 sets FLUX.1-schnell q4 / 4 steps as the default. The Hugging Face repo black-forest-labs/FLUX.1-schnell is gated, and the Developer's download failed with HTTP 401 GatedRepoError. Agents may not create or change credentials. MFluxImageProvider runs offline, so the weights must be in the local HF cache, or at a path set in assets.mflux.model_path, before --render-local runs.

## Options

- **A: The owner accepts the FLUX.1-schnell licence on huggingface.co, runs `hf auth login` (or `huggingface-cli login` on older versions) on this Mac, then re-runs implementation from Step 2** — consequences: The Developer warms up the cache (the cached token is used without being read or printed) and finishes criteria 1–3. DEC-043 stays unchanged.; trade-offs: Needs a few minutes of the owner's time and leaves an HF token on the host. The owner accepts the FLUX licence terms.
- **B: The owner downloads the weights manually (after accepting the licence) into a local folder, then sets assets.mflux.model_path through a separate approved config change, or the warm-up uses it** — consequences: No token is needed later. The weights live at a fixed path that can sit on the synced drive for the two-Mac setup (DEC-037).; trade-offs: More manual steps. Pointing the provider at the path may need a config change outside this zero-code task.
- **C: Supersede DEC-043 with a non-gated model available in mflux** — consequences: Avoids HF authentication entirely.; trade-offs: It's a product decision. Quality and licence may differ, config and tests change, and that needs a separate task before BOT-029.
- **stop: Stop the run**

## Recommendation

A: it is the smallest step, it keeps DEC-043, and no code changes. The Developer continues from Step 2 of the existing plan and adds the minimal runbook note about the HF licence and login.

## Decision

**A: The owner accepts the FLUX.1-schnell licence on huggingface.co, runs `hf auth login` (or `huggingface-cli login` on older versions) on this Mac, then re-runs implementation from Step 2**



## Consequences

The Developer warms up the cache (the cached token is used without being read or printed) and finishes criteria 1–3. DEC-043 stays unchanged.
