---
id: DEC-108
type: decision
status: accepted
project: shitpost-bot
task: BOT-029
run: RUN-0089
decided_at: '2026-12-12T20:11:34+00:00'
decided_by: tg:1685033650
supersedes: null
superseded_by: null
---

# DEC-108: Who should run the BOT-029 real-device steps (installing tools, generating with mflux, rendering 5 videos, and running the ffprobe/ebur128 checks)?

## Context

BOT-029 changes no code; its evidence must come from real Apple-Silicon binaries and model weights, and criterion 4 needs a human in any case. On this host ffmpeg, ffprobe and mflux are not installed, there is no .venv, and the FLUX.1-schnell weights need a network download. A human must also supply a licensed music track for ASSET_ROOT/music (DEC-042). The agent rules forbid installing system services and changing the host without explicit authorization.

## Options

- **A: The human operator runs the runbook procedure in the plan on the Mac mini or MacBook Air, then supplies the outputs and their sign-off** — consequences: No agent touches the host. The evidence (ffprobe/ebur128 output, mflux sidecar, sign-off) is pasted back and Project OS records it.; trade-offs: Manual effort for the owner, but this is the most faithful real-device evidence and matches the 'zero code edits / manual operator verification' scope.
- **B: Authorize the Developer agent, with shell and network access on this Mac, to install ffmpeg (brew) and mflux (uv tool), create .venv, download the weights, and run generation, rendering and measurement; the human then reviews the outputs and signs off** — consequences: Criteria 1-3 are produced automatically with captured command output, and the owner only does criterion 4.; trade-offs: Changes the host machine (Homebrew packages, a uv tool, several GB of model cache), needs network access, and depends on the agent sandbox being able to use Metal/MLX. The human still has to provide the music track and the sign-off.
- **C: Postpone BOT-029 [stop]** — consequences: Issue #1 stays open.; trade-offs: No effort now; the hard quality gate stays unproven on real outputs.
- **stop: Stop the run**

## Recommendation

A

## Decision

**B: Authorize the Developer agent, with shell and network access on this Mac, to install ffmpeg (brew) and mflux (uv tool), create .venv, download the weights, and run generation, rendering and measurement; the human then reviews the outputs and signs off**



## Consequences

Criteria 1-3 are produced automatically with captured command output, and the owner only does criterion 4.
