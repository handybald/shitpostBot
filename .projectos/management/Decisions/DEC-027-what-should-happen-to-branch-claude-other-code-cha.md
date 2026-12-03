---
id: DEC-027
type: decision
status: accepted
project: shitpost-bot
task: BOT-013
run: RUN-0022
decided_at: '2026-12-01T23:24:08+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-027: What should happen to branch `claude/other-code-chats-visibility-tu3uhe`?

## Context

It adds PEXELS_API_KEY to setup and validation scripts and makes it a required variable. reel-composer-v2 already adds PEXELS_API_KEY (and Pixabay/Jamendo) to .env.example and conflicts with this branch there.

## Options

- **A: Close as replaced; redo the useful setup/validate hints inside BOT-B (as optional variables) [close]** — consequences: One fewer branch to merge; the branch stays on the remote until a human deletes it.; trade-offs: A little rework (about 10 lines).
- **B: Merge as is before v2 [merge]** — consequences: PEXELS becomes a required variable for deployment validation; the .env.example conflict must be resolved during the v2 rebase.; trade-offs: Keeps the history but adds conflict work and a strictness that may be wrong.
- **stop: Stop the run**

## Recommendation

close

## Decision

**A: Close as replaced; redo the useful setup/validate hints inside BOT-B (as optional variables) [close]**



## Consequences

One fewer branch to merge; the branch stays on the remote until a human deletes it.
