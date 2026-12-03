---
id: DEC-036
type: decision
status: accepted
project: shitpost-bot
task: BOT-014
run: RUN-0027
decided_at: '2026-12-02T00:10:16+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-036: Where should the YouTube refresh token be stored (E4-3)?

## Context

The global security policy says secrets live in the OS credential store. Issue #4 allows a secrets file or a keychain reference.

## Options

- **A: macOS Keychain, through the `keyring` library (a new dependency)** — consequences: YOUTUBE_TOKEN_STORE holds a keychain service or account reference.; trade-offs: Meets the policy, but adds one dependency and makes the tool macOS-centric.
- **B: A file outside the repository with mode 0600** — consequences: No new dependency.; trade-offs: Weaker than the policy requires.
- **stop: Stop the run**

## Recommendation

A

## Decision

**A: macOS Keychain, through the `keyring` library (a new dependency)**



## Consequences

YOUTUBE_TOKEN_STORE holds a keychain service or account reference.
