# Contributing

## Dev setup

macOS with zsh, Python 3 and `jq`. Nothing to build.

```bash
python3 -m unittest discover tests     # all tests; Telegram, Keychain and idle time are faked
zsh -n zsh/tg-notify.zsh               # syntax check
shellcheck bin/tg-notify               # lint, `brew install shellcheck`
```

CI runs the same checks, and also lints the workflows.

## Layout

- `bin/tg-notify`: sends messages, waits until you are away, and handles the Claude Code hooks.
- `zsh/tg-notify.zsh`: the zsh plugin that times commands.
- `tests/`: unit tests. `helpers.py` holds the fakes.

## Pull requests

`main` takes squash merges only, and the PR title becomes the commit message. Use a conventional title, such as `fix: ...` or `feat: ...`. Every change needs tests.

## Licence of contributions

By contributing, you agree that your contribution is licensed under the repository licence, the PolyForm Noncommercial License 1.0.0 (see `LICENSE`).
