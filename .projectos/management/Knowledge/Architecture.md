---
type: knowledge
topic: architecture
project: shitpost-bot
---

# Architecture

Full post-E2 system architecture documentation remains tracked in `BOT-012`. This document records verified architectural constraints from accepted decisions.

## Verified facts: renderer direction and superseded branches

[DEC-033](../Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md), accepted on 2026-12-02 for `BOT-014` in `RUN-0027`, supersedes both:

- [DEC-026](../Decisions/DEC-026-which-render-pipeline-should-become-the-basis-for-.md), option C: adopt `feature/reel-composer-v2` with optional ElevenLabs voiceover and a text-only fallback.
- [DEC-027](../Decisions/DEC-027-what-should-happen-to-branch-claude-other-code-cha.md), option A: close the claude branch as replaced and carry optional `PEXELS_API_KEY` setup/validation hints into `BOT-B`.

The accepted direction is to re-implement the renderer fresh per issue #1 using local Apple-Silicon providers, Remotion, and FFmpeg. Stock footage APIs and ElevenLabs are forbidden. `BOT-013`'s `BOT-B` and `BOT-D` are cancelled; E2 proceeds without Pexels or ElevenLabs code landing.

Both branches are closed as superseded: **do not merge, do not delete; retain untouched on the remote**.

- `origin/feature/reel-composer-v2`: reference-only, subject to the boundary below.
- `origin/claude/other-code-chats-visibility-tu3uhe`: do not port its `PEXELS_API_KEY` setup/validation hints.

### Reference-only boundary for reel-composer-v2

Allowed as reference only during fresh renderer work in `BOT-022`:

- CVE-patched Remotion version pin (no version number is asserted here).
- Caption line utilities / caption utilities.

Explicitly excluded: **do not port or merge**:

- Pexels, Pixabay, and Jamendo stock footage/audio sourcing, including `PEXELS_API_KEY` setup/validation hints.
- ElevenLabs voiceover / TTS integration.
- The v2 Gemini stock-footage quality check (footage QC).
