
<!-- local-qwen-router -->
## Hermes delegation
Handle routine work, edits and tests locally. Respect local-only requests.
For difficult debugging, independent design review or after two failed approaches,
run ~/.local/bin/hermes-route status to discover enabled reviewers.
If enabled, automatically consult one reviewer once per task. Prefer codex for
debugging and patch review, claude for design and tradeoffs. If only one is
enabled use it. Use medium effort for a focused question and high for complex
cross-module or concurrency problems. Announce the choice and reason.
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
