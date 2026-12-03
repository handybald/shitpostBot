# Plan — BOT-017

## Instructions for the developer (manager)

<!-- RUN-0040 · plan · manager · 2026-12-03T00:25:29+00:00 -->

## Acceptance criteria

1. `.projectos/management/Knowledge/Architecture.md` in the working directory preserves its Knowledge frontmatter (`type: knowledge`, `topic: architecture`, `project: shitpost-bot`), cites `DEC-033` (superseding `DEC-026` and `DEC-027`), marks `origin/feature/reel-composer-v2` and `origin/claude/other-code-chats-visibility-tu3uhe` as closed/superseded (do not merge, do not delete), and lists the reference-only `reel-composer-v2` reuse boundary (allowed as reference only: CVE-patched Remotion version pin and caption line utilities; excluded: Pexels/Pixabay/Jamendo stock sourcing, `PEXELS_API_KEY` hints, ElevenLabs voiceover, and v2 Gemini footage QC).
2. `.projectos/management/Knowledge/Integrations.md` in the working directory preserves its Knowledge frontmatter (`type: knowledge`, `topic: integrations`, `project: shitpost-bot`) and records the `DEC-035` confirmation that the free Remotion licence applies to this project and unblocks E2-5 (`BOT-022`).
3. `git branch -a` confirms both remote branches (`remotes/origin/feature/reel-composer-v2` and `remotes/origin/claude/other-code-chats-visibility-tu3uhe`) remain listed and untouched.
4. `git status --short` shows only `.projectos/management/Knowledge/Architecture.md` and `.projectos/management/Knowledge/Integrations.md` changed/created; no application code, no `Tasks/`/`Decisions/`/`Reports/` files, and no snapshot files are modified.

## Context note (worktree vs snapshot)

Because `.projectos/` is not yet tracked in the committed git tree (see `DEC-045`), `.projectos/management/Knowledge/Architecture.md` and `.projectos/management/Knowledge/Integrations.md` do not exist on disk in the isolated worktree yet; their current 9-line placeholder versions live in the read-only Project OS snapshot (`context/current/.projectos/management/Knowledge/`).

- **Do NOT edit anything inside the read-only snapshot directory.**
- Create/write `.projectos/management/Knowledge/Architecture.md` and `.projectos/management/Knowledge/Integrations.md` in your **working directory**, preserving the exact YAML frontmatter and top-level `# Architecture` / `# Integrations` headings from the snapshot placeholders.

## Files to create / update (working directory)

### 1. `.projectos/management/Knowledge/Architecture.md`

Start from the snapshot frontmatter and heading:

```markdown
---
type: knowledge
topic: architecture
project: shitpost-bot
---

# Architecture
```

Replace the placeholder blockquote with concise, factual sections clearly marking **Verified facts** (with ADR citations) and noting that the complete post-E2 architecture inventory remains tracked in `BOT-012`:

- **Scope note**: State that full post-E2 system architecture documentation is tracked in `BOT-012`; this document currently records verified architectural constraints from accepted ADRs.
- **Renderer Architecture & Superseded Branches (`DEC-033`)** (verified facts):
  - **Accepted decision**: `DEC-033` (accepted `2026-12-02`, task `BOT-014`, run `RUN-0027`) supersedes both `DEC-026` (option C: adopting `feature/reel-composer-v2` with an optional ElevenLabs fallback) and `DEC-027` (option A: closing `claude/other-code-chats-visibility-tu3uhe` as replaced and carrying `PEXELS_API_KEY` hints into `BOT-B`).
  - **Active direction**: Re-implement the renderer fresh per issue #1 using local Apple-Silicon providers, Remotion, and FFmpeg. Stock footage APIs and ElevenLabs are forbidden; `BOT-013`'s `BOT-B` and `BOT-D` are cancelled, and E2 proceeds without Pexels or ElevenLabs code landing.
  - **Superseded branches — do not merge, do not delete**:
    - `origin/feature/reel-composer-v2` (`feature/reel-composer-v2`): closed as superseded; retain untouched on the remote; reference-only.
    - `origin/claude/other-code-chats-visibility-tu3uhe` (`claude/other-code-chats-visibility-tu3uhe`): closed as superseded; retain untouched on the remote; do not merge or port `PEXELS_API_KEY` setup/validation hints.
  - **Reference-only reuse boundary for `reel-composer-v2`**:
    - *Allowed as reference only*:
      - Remotion version pin (CVE-patched pin to consult during fresh renderer work in `BOT-022`; do not invent an unverified version string).
      - Caption line utilities / caption utilities.
    - *Explicitly excluded (do not port or merge)*:
      - Stock footage and audio sourcing (`Pexels`, `Pixabay`, `Jamendo`) and `PEXELS_API_KEY` setup/validation hints.
      - `ElevenLabs` voiceover / TTS integration.
      - `reel-composer-v2` Gemini stock-footage quality check (footage QC).

### 2. `.projectos/management/Knowledge/Integrations.md`

Start from the snapshot frontmatter and heading:

```markdown
---
type: knowledge
topic: integrations
project: shitpost-bot
---

# Integrations
```

Replace the placeholder blockquote with concise, factual sections clearly marking **Verified facts** and noting that the full post-E2 integrations inventory remains tracked in `BOT-012`:

- **Scope note**: State that the full post-E2 external integrations inventory is tracked in `BOT-012`; this document currently records verified integration and licensing constraints from accepted decisions.
- **Remotion Licensing (`DEC-035`)** (verified facts):
  - **Accepted decision**: `DEC-035` (accepted `2026-12-02`, task `BOT-014`, run `RUN-0027`, option A).
  - **Licence eligibility**: Confirmed that the **free Remotion licence** applies to this project (Remotion's licence is free for individuals and very small companies; larger organisations require a paid company licence).
  - **Impact**: No company licence purchase is required; E2-5 (`BOT-022`, fresh Remotion TypeScript renderer) is cleared to proceed.
- **Excluded Third-Party Media/TTS Integrations (`DEC-033`)** (brief cross-reference):
  - Per `DEC-033`, stock-media providers (`Pexels`, `Pixabay`, `Jamendo`) and `ElevenLabs` TTS are excluded from the issue #1 local-generation pipeline (see `Architecture.md`).

## Conventions and guardrails

- Follow `AGENTS.md` and `Constitution.md`: keep documentation short, distinguish verified facts from inferences, and cite accepted decision IDs (`DEC-033`, `DEC-035`, `DEC-026`, `DEC-027`). Do not record unverified version numbers or speculative details.
- Do not modify application code, tests, `.gitignore`, or any file outside `.projectos/management/Knowledge/Architecture.md` and `.projectos/management/Knowledge/Integrations.md`.
- Do not create parallel summary/notes files or touch `Tasks/`, `Decisions/`, `Reports/`, or Project OS config.
- Do not delete, checkout, merge, rebase, commit, or push any git branches.

## Verification steps (record concrete evidence in your `verification` items)

1. Read back `.projectos/management/Knowledge/Architecture.md` and `.projectos/management/Knowledge/Integrations.md` in the working directory and confirm every acceptance criterion is satisfied.
2. Run `git branch -a` (read-only) and record the matching output lines showing `remotes/origin/feature/reel-composer-v2` and `remotes/origin/claude/other-code-chats-visibility-tu3uhe` remain intact.
3. Run `git status --short` (read-only) and record the output confirming only the two target Knowledge files were added/modified.
