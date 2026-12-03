---
type: knowledge
topic: integrations
project: shitpost-bot
---

# Integrations

The full post-E2 external integrations inventory remains tracked in `BOT-012`. This document records verified integration and licensing constraints from accepted decisions.

## Verified facts: Remotion licensing

[DEC-035](../Decisions/DEC-035-confirm-remotion-licence-eligibility-for-this-proj.md), accepted on 2026-12-02 for `BOT-014` in `RUN-0027`, selects option A: **the free Remotion licence applies to this project**.

The decision records that Remotion's free licence covers individuals and very small companies, while larger organisations require a paid company licence. Under this accepted confirmation, no company licence purchase is required; E2-5 (`BOT-022`, the fresh Remotion TypeScript renderer) is cleared to proceed.

## Verified facts: excluded media and TTS integrations

Per [DEC-033](../Decisions/DEC-033-supersede-dec-026-and-dec-027-with-the-issue-1-loc.md), Pexels, Pixabay, and Jamendo stock-media sourcing and ElevenLabs TTS are excluded from the issue #1 local-generation pipeline. See [Architecture](Architecture.md) for branch supersession and the reference-only v2 boundary.
