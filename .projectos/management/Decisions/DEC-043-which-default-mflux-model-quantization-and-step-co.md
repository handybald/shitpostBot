---
id: DEC-043
type: decision
status: accepted
project: shitpost-bot
task: BOT-021
run: null
decided_at: '2026-12-02T22:23:03+00:00'
decided_by: local:ratatosk
supersedes: null
superseded_by: null
---

# DEC-043: Which default mflux model, quantization, and step count should config/config.yaml specify for MFluxImageProvider?

## Context

DEC-037 confirms mflux runs locally on whichever Mac invokes it (MacBook Air M5 or 16 GB Mac mini M4) and writes into asset_root, but neither config/config.yaml nor any accepted ADR pins the default model (e.g., flux schnell vs dev) or quantization (4-bit vs 8-bit).

Blocks: BOT-021, BOT-029

## Options

- **A: Default to FLUX.1-schnell at 4-bit quantization (4 steps) for fast execution and 16 GB compatibility, with config overrides for dev/8-bit on M5**
- **B: Default to FLUX.1-dev at 8-bit quantization for higher visual quality on MacBook Air M5, accepting slower/higher-RAM runs on 16 GB machines**
- **other: Other: give your answer with --note**

## Recommendation

_none_

## Decision

**A: Default to FLUX.1-schnell at 4-bit quantization (4 steps) for fast execution and 16 GB compatibility, with config overrides for dev/8-bit on M5**



## Consequences

_not stated_
