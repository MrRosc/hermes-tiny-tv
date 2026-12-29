# Hermes Tiny TV · Install with Hermes

**0.1.0-alpha.7** · Give this file to Hermes or another assistant and choose one goal. This file alone is enough to plan.

**Keep the guide you started with.** Use the folder containing `plugin.yaml` and `client/` for all viewer commands.

| Starting point | Viewer folder | Linux plugin installation |
| --- | --- | --- |
| GitHub checkout or extracted source ZIP | Repository root | G1 → G2B → G3 with GitHub access |
| Matching alpha.7 R2 offline kit | `viewer/` inside the kit | G1 → G2A → G3 using the bundle in `gateway/` |

For GitHub, use this file from the repository root. The source ZIP does not include a bundle. For the offline kit, keep using its `viewer/INSTALL_FOR_AI.md`. The older files inside the bundle do not contain the final release references.

**Bell commands depend on the installed gateway version.** Use the configured owner's private Telegram chat with the bot. If a group topic returns an owner-only warning, switch to the private chat and check `/tvbell` there. This checks the count without clearing it.

On alpha.7, reply to a specific report with `/tvseen` or send it by itself while idle to choose one message. Match numbered buttons to the current list. `/tvseen_all` clears all tracked notifications, including any tracked since the list opened. On earlier versions, `/tvseen` clears everything. Do not acknowledge any alerts for the user. The owner should review the pending reports first.

## A message to send your assistant

> Read INSTALL_FOR_AI.md. Help me try Hermes Tiny TV. Ask which result I want if it is unclear. Give me one step at a time in my language. Name the computer and the expected result. Wait for evidence before continuing. Leave the gateway serving this chat running.

**Verify the source before running any code, including the demo.** Use the project repository or a kit from a known maintainer. If someone forwarded it, confirm the archive checksum through a separate trusted channel. The `Bundle` hash covers only the `.bundle` file. It does not cover the ZIP, viewer or this guide. The release data at the end identifies the source for each route. A matching hash alone cannot identify the publisher. If origin is uncertain, stop at planning.

## Pick one goal

| I want to… | Follow | Finish when |
| --- | --- | --- |
| See the Windows demo | D only | The 18-second tour finishes |
| Check a preflashed TV without a server | USB only | The 12 captions appear on the panel |
| Install the plugin in a fresh Linux test profile | G1–G3 | The plugin is enabled and one sender is configured |
| See a real request on Windows | G1–G3, then L1–L2 | A request to the test bot changes the live display |
| Connect the Hermes that is answering me | Existing bot · plan the connection | The user has a plan for the active profile |

## Resume from the last confirmed result

Read the user's last message before choosing a command. **Creating the profile installs nothing.** If the user only created `tinytest`, the plugin is still missing.

| Last confirmed result | Give only this next step |
| --- | --- |
| Fresh profile created, kit or bundle available, including offline | **G2A** on Linux |
| Fresh profile created, GitHub requested with access | **G2B** on Linux |
| Fresh profile created, source unknown | Ask whether they want GitHub or have the matching offline kit |
| G2A or G2B installed the plugin successfully with activation deferred | **G3** on Linux |
| Setup already started the test gateway | **L1** snapshot check, then Windows |

## When Hermes is the installer

If you are answering over Telegram, keep this conversation available. Identify the machine, account and profile your terminal actually controls. A server terminal cannot open a window or choose a USB port on the user's PC. If your shell is on Linux, hand Windows steps to the person at the PC. Do not report a window or TV frame until someone confirms it.

### Existing bot · plan the connection

**This same bot can drive a Windows display.** Its Linux plugin writes `status.json`. Windows reads it over SSH and drives the screen over USB. No USB forwarding is needed. A test bot shows only its own activity.

**Plan only.** If asked to plan, use the supplied facts and list unknowns. Do not inspect a host or run commands. Keep G1–G3 and L1 for a separate test installation. Never start a second gateway with the same bot token. Keep its gateway running and its token private.

1. **Check what already works.** Distinguish earlier test results from current evidence. With read access authorized, identify the serving profile, gateway version, plugin version and sender configuration. Look for two valid snapshots with increasing `updated_ms` about four seconds apart while idle. A single file can survive shutdown. If the writer works, keep it. A missing snapshot can mean the sender list is empty. A different kit version alone is no reason to reinstall.
2. **Check the connection.** Confirm a trusted viewer source, a readable path on the SSH host and the board details below. On Windows, adapt L2 to the actual profile or export path. Never use the sample `tinytest` path for this bot. Confirm **Live** and an activity change during a request to this chat. If expected transitions are missing, check the sender filter and profile path first. Then verify the same change on the TV.
3. **If an installation or repair is needed**, give the operator this recovery plan and stop. Leave changes to a separately authorized admin session that works without Telegram.

### Before a change · operator checklist

- Record the exact service, profile, process identity, installed revision and enabled state. Secure a restorable copy of the relevant configuration, plugin files, metadata and data. Check that the bot answers and no tasks are running.
- Check the installed version's help and [gateway documentation](https://hermesagent.com/docs/developer-guide/gateway-internals) for profile-specific activation. A socket or an enabled entry alone proves nothing about live loading. A plugin reload can affect other plugins. Never trigger one as a probe. If support is unclear or a restart is needed, agree on a maintenance window first.
- After an approved reload, verify the same gateway process and profile, the expected plugin activation, two advancing snapshots and a real request. A timeout leaves the outcome unknown. Inspect first. Never retry or roll back while the operation may still be running.
- **Rollback after a confirmed failure.** Check for intervening edits and stop on conflict. From the independent terminal, undo only this change. Restore the previous version and settings, or disable and set aside only the newly added plugin if none existed. Preserve later data. Use the previously agreed activation method. Verify that the bot responds and its previous behavior returns. If you added the first writer, confirm updates have stopped.

### What Windows can see

The snapshot contains `v`, `state`, `updated_ms` and optionally `pending`. The count covers distinct report titles awaiting acknowledgment. A value of 10 means ten or more. The timestamp records a write, including routine heartbeats. The file reveals activity and timing. It contains no message text, titles, tool arguments, results or chat IDs. Keep `bell.json` and the reply index private.

A normal SSH login can do more than the viewer needs. For status-only access, have an administrator publish just the fresh snapshot to a separate read-only location, preserving its timestamp. Give a dedicated account access to that export only. Restrict its key to a fixed server-side reader. Test that updates arrive and the key cannot open a shell or read other files. The kit does not configure SSH. With a restricted key the server selects the file. See the [optional access design](docs/architecture.md) in the viewer folder.

**For every step** · Give the step ID, machine, next action and expected result. If the target is unclear, ask which account and machine to use. Use tools only on an authorized target. Otherwise guide the user. Show only the current step. Wait for the actual result before giving the next command. If a prerequisite is missing or a command fails, stop there. Ask for a short redacted error. If a G2 check exits silently, stop and verify the folder, filenames and LF line endings. Never ask for tokens, keys, passwords or a full configuration in chat. Report what was actually observed.

## D · Windows demo

Open PowerShell in the folder containing `plugin.yaml` and `client/`. Use the repository root for GitHub or `viewer/` for the extracted kit. Use Python 3.11 or later with Tk and pip. You can do this without Hermes, GitHub, Telegram, SSH or hardware. Run one line at a time.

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

**After profile creation, choose one installation source.** Use G2B for GitHub or G2A for the matching offline kit. An offline machine needs the bundle. Never jump from profile creation to activation. Keep `-p tinytest` on every subsequent Hermes command, including cleanup.

## G2 · Linux source

For GitHub, open a Linux terminal in the repository root or a folder containing an unchanged copy of this `INSTALL_FOR_AI.md`. For the offline kit, copy its `viewer/INSTALL_FOR_AI.md` and the `.bundle` from `gateway/` to a new Linux folder such as `~/tiny-tv-test` (no spaces or URL punctuation). In a new shell always return to that folder. Use the trusted file with Linux line endings (LF). Check the folder contains this file before continuing. Never save a copy generated in chat.

**Choose one block.** Point to G2A or G2B by name. Use the full block directly from the file. If you cannot copy it verbatim, have the operator copy it locally. The commands read or verify the release ID against this file. Never type the hashes, substitute `main` for `--ref` or switch sources after a failure. End this turn at G2. Ask whether installation succeeded with activation deferred. Give no G3 commands until the result is confirmed. Stop if the block fails or the security scan is blocked. Decline interactive configuration here.

### G2A · Kit with a local bundle

This verifies the bundle before cloning it and checks the exact commit before installation. The source folder must be new.

```sh
file=Hermes-Tiny-TV-0.1.0-alpha.7.bundle &&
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

### G2B · GitHub

Use this block for a GitHub installation on Linux. It reads the GitHub revision from the original guide. Keep credentials out of the command. The source ZIP is enough to get this guide, but the installer still needs GitHub access.

```sh
ref=$(grep -E '^GitHub [0-9a-f]{40}$' INSTALL_FOR_AI.md | cut -d' ' -f2) &&
test "${#ref}" -eq 40 &&
hermes -p tinytest plugins install MrRosc/hermes-tiny-tv --ref "$ref" --no-enable
```

Continue at G3 only on success. Installation leaves the plugin disabled.

## G3 · Linux activation after a confirmed plugin install

**Require a successful G2A or G2B result.** If only the profile exists, return to G2 and use the selected source. Never assume installation succeeded.

```sh
hermes -p tinytest plugins enable hermes-tiny-tv
hermes -p tinytest plugins list --user --json
```

Check for `hermes-tiny-tv`, `0.1.0-alpha.7` and `enabled`. The plugin stays quiet with no allowed sender. Have the user check locally that the sender list is empty before editing. The user should replace `YOUR_NUMERIC_TELEGRAM_ID` locally with their own numeric Telegram user ID, keeping the quotes and brackets. Stop if this would replace an existing entry.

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

In the same folder as step D, run its first two commands. Expect 12 rows. Use an existing trusted OpenSSH alias that works without prompts. The remote account needs Python 3.10 or newer as `python3` and read access to the snapshot. Replace `my-server` locally. Keep the explicit test profile path. For Docker or a separate export, use the path visible to the SSH account. It must start with `/` or `~/` and end with `/plugin-data/hermes-tiny-tv/status.json`.

```powershell
python -m client --ssh my-server --status '~/.hermes/profiles/tinytest/plugin-data/hermes-tiny-tv/status.json'
```

**Offline** means the viewer has no valid fresh snapshot. STANDBY alone proves nothing. SSH may be working. Never diagnose an SSH failure from the title alone. If the server file is fresh, first check the alias, test profile path and read permissions as seen by the SSH account. Then check clock alignment. Leave a running gateway alone.

**Live** means the viewer has a fresh status. Now ask the user to send a request to the **test bot**. Look for THINKING and a return to STANDBY. Record the result only after the user sees the change.

If SSH is missing, stop at L2 and explain what access the Windows PC needs. Never expose the entire profile to fix a read error.

## USB · check the TV before changing a server

A working TV can keep its firmware. For an unknown board, confirm the firmware and USB port before connecting. ESP32 and screen size alone cannot establish compatibility. The receiver must speak ESPD v2, advertise 240 × 240 JPEG support and accept the actual frame sizes. The tested ST7789 setup ran espdisp 0.8 with a 24,576-byte limit. Other boards may differ.

Use a data cable and close other serial clients. USB HELLO can turn off Wi-Fi on the reference firmware. If that would interrupt service or the port is uncertain, stop. Never scan ports or flash a board during this check.

Use the Windows folder and Python setup from D. In PowerShell, replace `COM12` with the confirmed port.

```powershell
python -m pip install -r client/requirements.txt
python -m client --check
python -m client --demo --port COM12
```

`--check` renders offline. The USB demo negotiates capabilities and checks frame acknowledgments. Confirm the 12 captions on the panel. For live use, close the desktop window and add `--port COM12` with the actual port to the working viewer command. Confirm a real request on the physical screen. See the [hardware guide](docs/hardware.md) for board details.

## Stop the test

Close the viewer. Use Ctrl+C only in the foreground test gateway terminal you started. If the user wants to disable the plugin for future tests, use the test account.

```sh
hermes -p tinytest plugins disable hermes-tiny-tv
```

Keep the test profile and the user's files in place.

## Release data for G2

G2B reads `GitHub`. G2A checks `Commit` and `Bundle`. The two revisions have identical plugin and viewer code. Only five documentation files differ.

```text
GitHub 09c8ecec963a778e19f0eaf4fbc06efe67f055a8
Commit dec342632891dcb4a5f60270b740a082d11dacd0
Bundle acfb64dd9a8efbc2ff2ac13cf5513ab993da6263b86d29d2f4a1607e3054ba8d
```
