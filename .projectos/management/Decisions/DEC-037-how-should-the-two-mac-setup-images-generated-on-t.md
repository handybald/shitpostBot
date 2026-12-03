---
id: DEC-037
type: adr
status: accepted
project: shitpost-bot
task: BOT-014
run: RUN-0027
decided_at: '2026-12-02T00:10:18+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-037: How should the two-Mac setup (images generated on the MacBook Air M5, rendering on the Mac mini M4) work in V2?

## Context

Issue #1 names both machines but does not say how assets move between them. The AssetProvider interface makes this swappable.

## Options

- **A: V2: providers run on the machine that invokes them; assets move through a shared or synced asset root. Remote invocation comes later as a separate provider.** — consequences: E2-4 stays local and simple.; trade-offs: Image generation on the mini (16 GB) may be slow or limited, and copying assets is a manual or sync step.
- **B: Add a provider that calls mflux on the M5 over SSH in V2** — consequences: Adds a new task, plus SSH key setup.; trade-offs: Automated, but adds security and ops surface.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: V2: providers run on the machine that invokes them; assets move through a shared or synced asset root. Remote invocation comes later as a separate provider.**



## Consequences

E2-4 stays local and simple.
