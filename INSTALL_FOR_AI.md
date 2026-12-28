# Hermes Tiny TV · Install with Hermes

**0.1.0-alpha.6** · Give this file to Hermes or another assistant. Use one goal at a time, especially with a small model. The kit contains the software. This file alone is enough to plan.

## A message to send your assistant

> Read INSTALL_FOR_AI.md. Help me try Hermes Tiny TV. Ask which result I want if it is unclear. Give me one step at a time in my language. Name the computer and the expected result. Wait for evidence before continuing. Leave the gateway serving this chat running.

## Pick one goal

| I want to… | Follow | Finish when |
| --- | --- | --- |
| See the Windows demo | D only | The 18-second tour finishes |
| Install the plugin in a fresh Linux test profile | G1–G3 | The plugin is enabled and one sender is configured |
| See a real request on Windows | G1–G3, then L1–L2 | A request to the test bot changes the live display |
| Change the Hermes that is answering me | Read the section below and stop | The user has a plan for the active profile |

## Resume from the last confirmed result

Read the user's last message before choosing a command. **Creating the profile installs nothing.** If the user only created `tinytest`, the plugin is still missing.

| Last confirmed result | Give only this next step |
| --- | --- |
| Fresh profile created, kit or bundle available, including offline | **G2A** on Linux |
| Fresh profile created, GitHub requested with access | **G2B** on Linux |
| Fresh profile created, source unknown | Ask whether they have the kit |
| G2A or G2B installed the plugin successfully with activation deferred | **G3** on Linux |
| Setup already started the test gateway | **L1** snapshot check, then Windows |

## When Hermes is the installer

If you are answering over Telegram, keep this conversation available. Identify the machine, account and profile your terminal actually controls. A server terminal cannot open a window or choose a USB port on the user's PC. If your shell is on Linux, hand Windows steps to the person at the PC. Do not report a window or TV frame until someone confirms it.

### Existing bot · plan the connection

**Yes, this same bot can drive a Windows display from a Linux server.** The plugin runs in the bot's own profile. It writes a status file. Windows reads that file over SSH and controls the USB screen locally. A separate test bot only shows its own events.

For a request about this conversation, give that explanation and the following plan. Stop before changes.

1. Confirm the active profile, its host and whether the plugin already writes a fresh snapshot. Ask for a yes or no if you cannot inspect them. Keep paths private.
2. If a working plugin is present, plan to connect the viewer to its existing snapshot. The example path for `tinytest` is wrong for the active bot.
3. If a change is needed, plan it from an independent admin session with a backup and a way to restore the previous configuration. Keep the gateway carrying this chat running. Never reuse its bot token in a second gateway.

The fresh test steps below cover another account. Do not run them on the serving account. For a preview on Windows, use D.

**For every step** · Give the step ID, machine, next action and expected result. If the target is unclear, ask which account and machine to use. Use tools only on an authorized target. Otherwise guide the user. Show only the current step. Wait for the actual result before giving the next command. If a prerequisite is missing or a command fails, stop there. Ask for a short redacted error. If a G2 check exits silently, stop and verify the folder, filenames and LF line endings. Never ask for tokens, keys, passwords or a full configuration in chat. Report what was actually observed.

## D · Windows demo

Extract the whole kit. Open PowerShell in the `viewer` folder containing `plugin.yaml` and `client`. In a source checkout, use the repository root. Use Python 3.11 or later with Tk and pip. You can do this without Hermes, GitHub, Telegram, SSH or hardware. Run one line at a time.

```powershell
python -m pip install -r client/requirements-preview.txt
python -m client --check
python -m client --demo
```

Expect a successful dependency install, then 12 check rows, then a window with 12 captions. The white 9 turns red and pulses. The bell clears on STANDBY. The stock theme shows words on black. **Stop here for the demo.**

## G1 · Linux test account

Use Hermes Agent 1.1.1, Git, standard Linux utilities and Python 3.10+ as `python3` on a separate test account or installation. Confirm the account, Hermes home and terminal first. A separate profile can still inherit default logins. If `tinytest` already exists or you cannot tell which profile is active, stop and resolve the conflict. Never overwrite an existing profile.

```sh
hermes profile create tinytest --no-alias --no-credentials --no-skills
```

**Profile created? Go to G2A for a kit or an offline machine.** Use G2B only for a requested GitHub install. Never jump from profile creation to activation. Keep `-p tinytest` on every subsequent Hermes command, including cleanup.

## G2 · Linux source

Copy this original file as `INSTALL_FOR_AI.md` into a fresh Linux folder with a simple path like `~/tiny-tv-test` (no spaces or URL punctuation). For the local install, copy the `.bundle` from `gateway` beside it. In a new shell always return to that folder. Use the trusted file with Linux line endings (LF). Check the folder contains this file before continuing. Never save a copy generated in chat.

**Choose one block.** Point to G2A or G2B by name. Use the full block directly from the file. If you cannot copy it verbatim, have the operator copy it locally. The commands read or verify the release ID against this file. Never type the hashes, substitute `main` for `--ref` or switch sources after a failure. End this turn at G2. Ask whether installation succeeded with activation deferred. Give no G3 commands until the result is confirmed. Stop if the block fails or the security scan is blocked. Decline interactive configuration here.

### G2A · Kit with a local bundle

This verifies the bundle before cloning it and checks the exact commit before installation. The source folder must be new.

```sh
file=Hermes-Tiny-TV-0.1.0-alpha.6.bundle &&
test ! -e hermes-tiny-tv &&
sum=$(sha256sum "$file" | cut -d' ' -f1) &&
test "${#sum}" -eq 64 &&
grep -Fxq "Bundle $sum" INSTALL_FOR_AI.md &&
git clone --branch main "./$file" hermes-tiny-tv &&
ref=$(git -C hermes-tiny-tv rev-parse HEAD) &&
test "${#ref}" -eq 40 &&
grep -Fxq "Commit $ref" INSTALL_FOR_AI.md &&
hermes -p tinytest plugins install "file://$PWD/hermes-tiny-tv" --ref "$ref" --no-enable
```

Keep the checkout. Continue at G3 only after a successful installation. **Skip G2B.**

### G2B · GitHub only on request

Use this alternative only with existing access when the owner chose GitHub. Keep credentials out of the command.

```sh
ref=$(grep -E '^Commit [0-9a-f]{40}$' INSTALL_FOR_AI.md | cut -d' ' -f2) &&
test "${#ref}" -eq 40 &&
hermes -p tinytest plugins install MrRosc/hermes-tiny-tv --ref "$ref" --no-enable
```

Continue at G3 only on success. Installation leaves the plugin disabled.

## G3 · Linux activation after a confirmed plugin install

**Require a successful G2A or G2B result.** If only the profile exists, go back to G2. If the user has the kit, give G2A and stop. Never assume installation succeeded.

```sh
hermes -p tinytest plugins enable hermes-tiny-tv
hermes -p tinytest plugins list --user --json
```

Check for `hermes-tiny-tv`, `0.1.0-alpha.6` and `enabled`. The plugin stays quiet with no allowed sender. Have the user check locally that the sender list is empty before editing. The user should replace `YOUR_NUMERIC_TELEGRAM_ID` locally with their own numeric Telegram user ID, keeping the quotes and brackets. Stop if this would replace an existing entry.

```sh
hermes -p tinytest config set plugins.entries.hermes-tiny-tv.settings.allowed_senders '["YOUR_NUMERIC_TELEGRAM_ID"]'
hermes -p tinytest config get plugins.entries.hermes-tiny-tv.settings.allowed_senders --json
```

Ask for a yes or no after the user verifies the list contains only their ID. Keep the value private. **Stop here for installation only.** An enabled plugin alone cannot prove a live connection.

## L1 · Linux test gateway

The user needs a configured model and a separate Telegram test bot. If the test gateway is already running and configured, skip setup and startup and check the snapshot. Set up only the missing parts in a private terminal. Enter secrets only in local prompts. The bot must also allow this user.

```sh
hermes -p tinytest setup
hermes -p tinytest gateway setup
```

**Is the test gateway already running?** If yes, skip the next command. If unsure, check before proceeding. Only if it is stopped, start it in a separate terminal and leave it open.

```sh
hermes -p tinytest gateway run
```

Confirm a fresh `~/.hermes/profiles/tinytest/plugin-data/hermes-tiny-tv/status.json` in a default setup. Its timestamp should advance about every four seconds while idle.

## L2 · Windows live viewer

From `viewer` run the first two lines of D. Expect 12 rows. Use an existing trusted OpenSSH alias that works without prompts. The remote account needs `python3` and read access to the snapshot. Replace `my-server` locally. Keep the explicit test profile path. For Docker or a different account, use the absolute path visible to the SSH login.

```powershell
python -m client --ssh my-server --status '~/.hermes/profiles/tinytest/plugin-data/hermes-tiny-tv/status.json'
```

**Offline** means the viewer has no valid fresh snapshot. STANDBY alone proves nothing. SSH may be working. Never diagnose an SSH failure from the title alone. If the server file is fresh, first check the alias, test profile path and read permissions as seen by the SSH account. Then check clock alignment. Leave a running gateway alone.

**Live** means the viewer has a fresh status. Now ask the user to send a request to the **test bot**. Look for THINKING and a return to STANDBY. Record the result only after the user sees the change.

If SSH is missing, stop at L2 and explain what access the Windows PC needs. Never expose the entire profile to fix a read error.

For an identified, preflashed 240 × 240 ESPD v2 TV, see `viewer/docs/hardware.md` in the kit. Close the desktop viewer before switching. Leave firmware and the optional bell unchanged during setup.

## Stop the test

Close the viewer. Use Ctrl+C only in the foreground test gateway terminal you started. If the user wants to disable the plugin for future tests, use the test account.

```sh
hermes -p tinytest plugins disable hermes-tiny-tv
```

Keep the test profile and the user's files in place.

## Release data for G2

```text
Commit 31d00a3754672a1b88d74ef00c3ffd871e2cdc82
Bundle 15a7ee1b6f8077788c5d1466a69c7e3e1d671e3089a18d0ff25874e4b532c952
```
