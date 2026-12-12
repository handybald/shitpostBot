---
id: DEC-102
type: decision
status: accepted
project: shitpost-bot
task: BOT-022
run: RUN-0071
decided_at: '2026-12-09T22:04:55+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-102: How should the render:smoke acceptance evidence be produced?

## Context

render:smoke writes renderer/out/ and needs network once to download Remotion's headless Chrome. DEC-098 authorized adding renderer checks, but only typecheck and test were configured. No one has run the smoke render.

## Options

- **A: Add render:smoke to the Project OS verification component, with the browser download in a network-enabled prepare step** — consequences: Project OS runs and records the smoke render on every run.; trade-offs: Slower verification; network needed during prepare.
- **B: A human runs `npm --prefix renderer run render:smoke` once on the Mac mini and supplies the JSON summary** — consequences: One-off evidence; no change to the verification config.; trade-offs: Manual and not repeatable automatically.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: Add render:smoke to the Project OS verification component, with the browser download in a network-enabled prepare step**



## Consequences

Project OS runs and records the smoke render on every run.
