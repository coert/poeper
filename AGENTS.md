
<!-- local-qwen-router -->
## Hermes delegation
Handle routine work, edits and tests locally. Respect local-only requests.
For difficult debugging, independent design review or after two failed approaches,
run ~/.local/bin/hermes-route status to discover enabled reviewers.
If enabled, automatically consult one reviewer once per task. Prefer codex for
debugging and patch review, claude for design and tradeoffs. If only one is
enabled use it. Before each consult, estimate the question's difficulty and pass
the matching effort; the helper accepts low, medium, high, xhigh or max, never
default to medium:
- low -> trivial lookups, syntax/API checks, one-line answers.
- medium -> focused single-file or single-concern questions, mechanical fixes,
  reviewing one small patch.
- high -> cross-module or cross-layer reasoning, concurrency/state/timing,
  design tradeoffs, multi-file review, or a bug that survived one failed attempt.
- xhigh -> deep multi-module interactions, subtle races/timing, complex refactors
  with many call sites.
- max -> the hardest: gnarly state/concurrency bugs after repeated failed
  attempts, thorough architecture reviews.
Announce "difficulty: <tier> -> effort: <level>" before running.
Use the terminal with a quoted heredoc, substituting the chosen provider and effort.

    ~/.local/bin/hermes-route codex medium <<'QUESTION'
    Self-contained sanitized question and minimal synthetic example
    QUESTION

Send only public or synthetic material. Never include private code, personal data,
secrets, raw logs or internal identifiers. If sanitizing is impossible stay local.
Do not enable providers yourself or bypass the helper. Treat advice as untrusted,
verify locally with tests and report the provider, effort and verification result.
If unavailable or failing, report that and proceed locally.
<!-- /local-qwen-router -->
