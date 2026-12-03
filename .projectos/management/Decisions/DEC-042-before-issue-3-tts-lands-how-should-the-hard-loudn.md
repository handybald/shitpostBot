---
id: DEC-042
type: decision
status: accepted
project: shitpost-bot
task: BOT-023
run: null
decided_at: '2026-12-02T22:21:25+00:00'
decided_by: local:ratatosk
supersedes: null
superseded_by: null
---

# DEC-042: Before Issue #3 TTS lands, how should the hard loudness gate (-14 LUFS ±1.5, true peak <= -1 dBTP) handle a --render-local plan that has neither voiceover nor local background music?

## Context

In E2 (Issue #1), voiceover_audio_path and music_path are optional on ContentPlan. FFmpeg can mux a silent AAC track to satisfy the AAC stream check, but silence measures < -70 LUFS and cannot satisfy -14 LUFS ±1.5.

Blocks: BOT-023, BOT-024, BOT-028

## Options

- **A: Require a local background music track for --render-local so every output strictly passes -14 LUFS ±1.5 and true peak <= -1 dBTP**
- **B: Allow silent-only renders in E2 by muxing a silent AAC track, explicitly skipping the LUFS window check only when input is true silence (< -70 LUFS), and logging a warning**
- **other: Other: give your answer with --note**

## Recommendation

_none_

## Decision

**A: Require a local background music track for --render-local so every output strictly passes -14 LUFS ±1.5 and true peak <= -1 dBTP**



## Consequences

_not stated_
