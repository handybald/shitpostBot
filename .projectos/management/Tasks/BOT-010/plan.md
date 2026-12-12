# Plan — BOT-010

## Instructions for the developer (manager)

<!-- RUN-0074 · plan · manager · 2026-12-06T00:44:07+00:00 -->

## Acceptance criteria
1. `grep -rn "query(.*).get(" src` returns nothing.
2. `grep -rn "query(.*).get(" tests` returns nothing. Tests call `.get()` too, so they raise the warning under `-W error` as well.
3. `python -m pytest -q -W error::sqlalchemy.exc.LegacyAPIWarning` passes. It must have the same pass count as plain `python -m pytest -q`, with no new failures.
4. No behaviour change: only the lookup call is replaced. Method signatures, return values and None handling stay the same.

## Background (checked in the repo)
SQLAlchemy 2.x: `Session.get(Entity, pk)` replaces `Query.get(pk)`. It works the same way: it checks the identity map first, then runs a SELECT by primary key, and returns `None` if nothing is found. The project's `requirements.txt` pins SQLAlchemy>=2.0.23. Every call site below uses a plain integer primary key with no query options or filters, so the swap is mechanical.

## Changes
Replace each `X.query(Model).get(key)` with `X.get(Model, key)`, where `X` is the session expression already used on that line (`self.session`, `session`, `session_b`).

### src/database/repositories.py (15 sites)
- Line 40: `self.session.query(Video).get(video_id)` → `self.session.get(Video, video_id)`
- Line 78: Music / music_id
- Line 112: Quote / quote_id
- Lines 137 and 149: GeneratedReel / reel_id
- Lines 272, 290, 307, 322, 340, 396 and 405: ScheduledPost / post_id
- Line 589: Job / job_id
- Lines 630 and 642: ScheduleConfig / config_id

### src/controllers/orchestrator.py
- Line 855 (`publish_now`): `session.query(ScheduledPost).get(scheduled_post_id)` → `session.get(ScheduledPost, scheduled_post_id)`

### tests
- tests/test_end_to_end_scheduling.py, lines 40, 50, 92 and 135: `session.query(ScheduledPost).get(post_id)` → `session.get(ScheduledPost, post_id)`
- tests/test_repositories_scheduling.py, line 41: `session_b.query(type(post)).get(post.id)` → `session_b.get(type(post), post.id)`

## Constraints
- Do not touch the other `.query(...)` uses (filter/all/first/count/order_by). They are not deprecated `Query.get` calls.
- Out of scope: `datetime.utcnow` and any other modernisation. Do not change pytest.ini or the filterwarnings configuration. Do not add dependencies.
- Line numbers may move a little after earlier edits. Re-run the grep to confirm that nothing is left.
- No new tests are needed: this is a like-for-like refactor and the existing repository and scheduling tests cover these paths.

## Evidence to report in `verification`
- Output of `grep -rn "query(.*).get(" src tests` (expected: empty).
- Summary line of `python -m pytest -q -W error::sqlalchemy.exc.LegacyAPIWarning`.
- Summary line of `python -m pytest -q`, including the warning count; it should drop from the reported 66.

## Human follow-ups
None.
