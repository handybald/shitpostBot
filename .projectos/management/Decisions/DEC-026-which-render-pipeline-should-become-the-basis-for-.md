---
id: DEC-026
type: adr
status: accepted
project: shitpost-bot
task: BOT-013
run: RUN-0022
decided_at: '2026-12-01T23:23:43+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-026: Which render pipeline should become the basis for good-quality local reels?

## Context

`feature/reel-composer-v2` replaces the ffmpeg pipeline, which is fixed at 13 seconds and uses ASS subtitles, with a Remotion renderer, ElevenLabs word-synced voiceover, Pexels/Pixabay/Jamendo sourcing and a Gemini-based footage quality check. It is unmerged, based on an old commit, conflicts with the scheduler branch, and cannot render without an ElevenLabs key.

## Options

- **A: Adopt reel-composer-v2 (rebase onto main after the scheduler branch is merged)** — consequences: Brings in the most advanced pipeline (captions timed to speech, footage QC). Requires Node/npm, ElevenLabs, Pexels/Pixabay/Jamendo keys, and Gemini for QC. Rebase work: two conflicts plus an Alembic port.; trade-offs: Best quality potential; highest integration effort and running cost (paid voiceover, licence checks).
- **B: Keep the ffmpeg pipeline and improve it (configurable duration, better captions, quality gate); archive v2** — consequences: No new runtime (Node) and no paid TTS. The v2 work is shelved.; trade-offs: Lower risk and cost; quality ceiling limited (no voiceover, static ASS timing).
- **C: Adopt v2 but make voiceover optional (text-only captions with a config-driven duration when ElevenLabs is not configured)** — consequences: Like A, plus a fallback path so local renders work without ElevenLabs. Adds scope to BOT-B/BOT-D.; trade-offs: Most flexible; more code paths to test.
- **stop: Stop the run**

## Recommendation

C: adopt v2, which has the strongest quality design, but require a no-ElevenLabs fallback so local renders do not depend on a paid service. Choose A if you already have an ElevenLabs commercial plan.

## Decision

**C: Adopt v2 but make voiceover optional (text-only captions with a config-driven duration when ElevenLabs is not configured)**



## Consequences

Like A, plus a fallback path so local renders work without ElevenLabs. Adds scope to BOT-B/BOT-D.
