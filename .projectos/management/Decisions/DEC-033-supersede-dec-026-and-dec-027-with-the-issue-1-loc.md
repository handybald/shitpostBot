---
id: DEC-033
type: adr
status: accepted
project: shitpost-bot
task: BOT-014
run: RUN-0027
decided_at: '2026-12-02T00:09:47+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-033: Supersede DEC-026 and DEC-027 with the issue #1 local-generation architecture?

## Context

DEC-026=C adopts reel-composer-v2, which sources Pexels, Pixabay and Jamendo, uses ElevenLabs and Gemini footage QC. DEC-027=A adds PEXELS_API_KEY hints. The objective's non-negotiables forbid stock footage and require local Apple-Silicon providers with Remotion and FFmpeg.

## Options

- **A: Supersede both. Re-implement the renderer per issue #1, using v2 only as reference for the Remotion version pin and caption utilities. Close the v2 and claude branches as superseded, without deleting them.** — consequences: BOT-013's BOT-B and BOT-D are cancelled. E2 proceeds as planned, and no PEXELS or ElevenLabs code lands.; trade-offs: Discards v2's footage QC and ElevenLabs work. The renderer must be rebuilt, partly from reference.
- **B: Keep DEC-026 and rebase v2 first** — consequences: Violates the non-negotiables, and issue #1's acceptance check that no Pexels is reachable would fail.; trade-offs: Reuses the most code, but contradicts the objective.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: Supersede both. Re-implement the renderer per issue #1, using v2 only as reference for the Remotion version pin and caption utilities. Close the v2 and claude branches as superseded, without deleting them.**



## Consequences

BOT-013's BOT-B and BOT-D are cancelled. E2 proceeds as planned, and no PEXELS or ElevenLabs code lands.
