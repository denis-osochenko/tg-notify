# tg-notify

Telegram alerts for macOS when you are away from the Mac (no keyboard or mouse input for 2 minutes):

- a terminal command that ran for 2 minutes or more has finished or failed
- Claude Code has been waiting for you for about 2 minutes

```
✅ mvn finished in 6m 12s (my-repo)
❌ gradlew failed (1) after 3m 4s (my-repo)
🤖 Claude needs your permission (my-repo)
Fix the login redirect
```

Any input in that terminal after the event cancels the alert, because you have seen it. For Claude, answering the permission prompt or sending a new prompt cancels it too, also in VS Code, which has no terminal. Each Claude session has at most one alert waiting: a newer one replaces it. Command alerts contain only the program name, exit code, duration and folder name, never the arguments. Claude alerts contain the folder name and the title of the session, never your prompts or Claude's replies. The title is the one you gave the session, or else the one Claude Code generated from the conversation.

## Requirements

macOS, zsh and `jq` (`brew install jq`). Claude Code is optional. The tests also need Python 3.

## Installation

The steps assume the repo is in `~/Pet/tg-notify`. If you clone it elsewhere, change the path in steps 1, 4, 5 and 6.

1. Clone the repo:

   ```sh
   git clone git@github.com:denis-osochenko/tg-notify.git ~/Pet/tg-notify
   ```

2. In Telegram, send `/newbot` to `@BotFather` and copy the token. Then open your new bot and send it any message, otherwise it is not allowed to write to you.

3. Save the token in Keychain. Paste it when prompted, so it does not end up in your shell history:

   ```sh
   security add-generic-password -U -a "$USER" -s tg-bot-token -w
   ```

4. Find your chat ID, save it in Keychain and get a test message:

   ```sh
   ~/Pet/tg-notify/bin/tg-notify setup
   ```

5. For command alerts, add this line to the end of `~/.zshrc` and open a new terminal tab:

   ```sh
   source ~/Pet/tg-notify/zsh/tg-notify.zsh
   ```

6. For Claude Code alerts, add these entries to the `hooks.Notification` and `hooks.Stop` arrays in `~/.claude/settings.json`, keeping any entries already there, and restart Claude Code:

   ```json
   {
     "hooks": {
       "Notification": [
         {
           "matcher": "permission_prompt|idle_prompt|elicitation_dialog|elicitation_url_dialog|agent_needs_input",
           "hooks": [
             {
               "type": "command",
               "command": "~/Pet/tg-notify/bin/tg-notify claude-hook",
               "async": true
             }
           ]
         }
       ],
       "Stop": [
         {
           "hooks": [
             {
               "type": "command",
               "command": "~/Pet/tg-notify/bin/tg-notify claude-hook",
               "async": true
             }
           ]
         }
       ]
     }
   }
   ```

   `Stop` is for the VS Code extension, which never sends `idle_prompt`. In a terminal it is ignored.

To check command alerts, run `perl -e 'sleep 125'` in a new tab and leave the keyboard and mouse alone.

## Settings

Set these in `~/.zshrc` before the `source` line.

| Variable | Default | Meaning |
| --- | --- | --- |
| `TG_NOTIFY_MIN_SECONDS` | `120` | Shortest command that can alert |
| `TG_NOTIFY_SKIP` | editors, shells, `ssh`, `python`, `claude`, ... | Programs that never alert, for example `TG_NOTIFY_SKIP=(claude vim ssh)`. Replaces the default list in `zsh/tg-notify.zsh` |
| `export TG_NOTIFY_AWAY_SECONDS` | `120` | Time without input that counts as away, for commands and Claude. Needs `export` |

## Troubleshooting

- Send a message by hand: `~/Pet/tg-notify/bin/tg-notify send "hello"`. Failed sends are also logged to `~/Library/Logs/tg-notify.log`.
- `setup` finds no messages: write to the bot again and rerun it. Telegram keeps unread messages for 24 hours only.
- No alert for a command: check that it is not in `TG_NOTIFY_SKIP`. Commands stopped with Ctrl-C never alert.

## Uninstall

Remove the line from `~/.zshrc` and the entries from `~/.claude/settings.json`, then delete the Keychain items:

```sh
security delete-generic-password -s tg-bot-token
security delete-generic-password -s tg-chat-id
```

## Tests

```sh
python3 -m unittest discover tests
```

Telegram, Keychain and idle time are faked, so nothing is sent.

## Development

Setup, tests and layout are in [CONTRIBUTING.md](CONTRIBUTING.md). Security reports: see [SECURITY.md](SECURITY.md).

## Licence

[PolyForm Noncommercial License 1.0.0](LICENSE). You may use, change and contribute, but you may not sell it. The source is available but this is not an OSI open source licence.
