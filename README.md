# Hermes Tiny TV

![Big intelligence. Tiny TV. A miniature display follows Hermes from a Telegram request through a web search to the finished reply.](docs/media/hermes-tiny-tv-banner.gif)

Send a request to **Hermes Agent** in Telegram and watch a DIY 240 × 240 ESP32 display follow along. A web search shows **SEARCHING**. A delegated task shows **WAITING**. Choose your own pictures and captions for all [12 states](docs/themes.md).

[See it in action](#see-it-in-action) · [Try the desktop demo](#try-the-18-second-demo) · [Install in a fresh Hermes profile](docs/install.md) · [Ask Hermes for help](#ask-hermes-for-help)

**Scheduled reports** can light up a small gold bell beside the picture. In your private chat with the bot, acknowledge [one report or all notifications](#turn-on-the-bell-in-telegram). The bell uses the existing gateway and viewer. It needs no extra package, Telegram account login or firmware change.

## See it in action

How many pixels does the Tiny TV have compared with the original Game Boy? Watch the TV change expression as Hermes looks up the screen resolution and calculates the answer.

<p align="center">
  <img src="docs/media/hermes-tiny-tv.gif" width="576" alt="A Telegram message is sent. The phone moves aside to reveal the TV switching from WORKING to SEARCHING, back to WORKING, then DONE and STANDBY.">
</p>

This five-second clip condenses a real Telegram exchange.

Both GIFs show a custom theme. The default viewer displays colored captions on black. [Start your own theme](docs/themes.md) with a single PNG.

## Development preview

**0.1.0-alpha.7** lets you acknowledge a single report by replying to it or choosing it from a list. Use `/tvseen_all` to clear all tracked notifications. **On alpha.6 and earlier, `/tvseen` clears every tracked title.** Check your gateway version first.

The USB viewer holds DONE and ERROR for two seconds after the TV acknowledges the frame. New activity takes priority, and the bell can still update during those two seconds.

In [live Telegram tests](docs/verification.md#alpha7-r2-results), a 240 × 240 TV showed two pending reports. Replying to one brought the count down to one. Selecting the other in Telegram removed the bell. A separate test cleared two reports at once. Testing on a second computer and display is still pending.

## Ask Hermes for help

Give Hermes or another assistant [INSTALL_FOR_AI.md](INSTALL_FOR_AI.md) from the repository root and name your goal. The short prompt asks the assistant to wait for each result before continuing. This helps smaller models stay on track. If Hermes serves your current Telegram chat, it can guide you through the Windows demo or help plan a separate test installation while that chat stays online.

### Which files do I need?

| What you have | Where to start |
| --- | --- |
| A repository checkout or an extracted source ZIP | Run the demo from the folder containing `plugin.yaml` and `client/`. This folder corresponds to `viewer/` in the test kit. |
| A matching offline Test Kit | Open `START-HERE.md`. For an offline plugin install, place `viewer/INSTALL_FOR_AI.md` and the `.bundle` from `gateway/` together on Linux. Follow G1, G2A and G3. |
| A Linux test machine with GitHub access | [Create a fresh profile](docs/install.md#1-create-a-test-profile), then use [option B](docs/install.md#option-b-from-github) and step 3. For an assistant, these steps are G1, G2B and G3. No offline kit is needed. |

The repository ZIP contains the viewer and both guides. The offline bundle is separate. The [installation test](docs/verification.md#github-source-and-offline-installation) used a private GitHub download on Windows and a local Git URL on Linux. Direct installation over HTTPS still needs testing. See the [alpha.7 profile tests](docs/verification.md#alpha7-r2-results) and the [earlier alpha.6 guide rehearsal](docs/verification.md#offline-guide-rehearsal).

## Try the 18-second demo

Use Python 3.11 or newer with Tk installed. If you downloaded the source ZIP, extract it first. Open a terminal in the folder that contains `plugin.yaml` and `client/`.

```sh
python -m pip install -r client/requirements-preview.txt
python -m client --check
python -m client --demo
```

A window cycles through 12 color-coded captions for 1.5 seconds each. Watch the sample count pass nine. The digit turns red and pulses, then clears during STANDBY. Press Escape to close early. On Windows you can double-click [Preview.cmd](Preview.cmd) after installing dependencies. The demo works without Hermes, a browser, a server or a USB device.

To add a character, create `private/theme` and put a single `default.png` inside. Add `searching.png` for searches or `waiting.png` for delegated work. The Windows launcher picks up this folder automatically.

```sh
python -m client --check --theme private/theme
python -m client --grid --theme private/theme
python -m client --demo --theme private/theme
```

## Hardware and credits

Thanks to **GrenkaGenka** for both projects behind the display setup.

- [GrenkaGenka/esp32_lcd](https://github.com/GrenkaGenka/esp32_lcd) provides the display firmware. For the ESP32-C3 SuperMini and ST7789 240 × 240 panel, use the [c3-st7789-240 branch](https://github.com/GrenkaGenka/esp32_lcd/tree/c3-st7789-240). The [reviewed revision](https://github.com/GrenkaGenka/esp32_lcd/tree/e9c993c52cf7d5616363a7446ab5b856a209a1a9) has conflicting MOSI pin references. Check the [hardware guide](docs/hardware.md) before wiring or flashing.
- [GrenkaGenka/espdisp-web](https://github.com/GrenkaGenka/espdisp-web) provides the companion browser interface and the [ESPD v2 protocol reference](https://github.com/GrenkaGenka/espdisp-web/blob/main/docs/protocol.md). Hermes Tiny TV sends frames directly over USB. Close any browser connection to the same port first.

## Use live activity in a development profile

Start with the [installation guide](docs/install.md) to install, enable and configure the plugin. For an existing test profile, the equivalent YAML settings appear below. Use either the guide's CLI commands or the YAML configuration. Start the viewer manually on the gateway computer or use [an existing SSH connection](#if-hermes-runs-on-a-server).

Use a disposable Telegram gateway profile with the Python SDK from [Hermes Agent v1.1.1](https://github.com/NousResearch/hermes-agent/tree/v1.1.1/hermes_sdk). The [plugin entry point](__init__.py) and [manifest](plugin.yaml) are in the repository root. Follow the [verification checklist](docs/verification.md) when testing plugin loading.

Merge the following settings into the test profile configuration. Replace the placeholder with your numeric Telegram user ID in quotes. Keep the actual settings out of Git. Reload the test profile after changing the list. Output stays disabled until the list contains a valid sender.

```yaml
plugins:
  entries:
    hermes-tiny-tv:
      settings:
        allowed_senders:
          - "YOUR_NUMERIC_TELEGRAM_ID"
```

When active, the plugin writes `status.json` to its SDK data directory, normally `<profile>/plugin-data/hermes-tiny-tv/`. Substitute the actual path in the command below. Add `--theme private/theme` if you created a theme.

```sh
python -m client --status /path/to/status.json
```

The window title shows **Live** for a fresh snapshot and **Offline** when the file is missing, invalid or stale. Add `--demo` to start with a caption tour. With `--status`, a real bell or any activity other than standby ends the tour, and the viewer never inserts sample counts.

For a physical TV, follow the [USB setup and reconnect checks](docs/hardware.md). The viewer retries the selected serial port in live mode. It never scans for devices or flashes firmware.

### If Hermes runs on a server

Use an existing, trusted OpenSSH alias with noninteractive access to the server and read access to the plugin's status file. The server needs Python 3.10+ as `python3`. The viewer uses the system SSH client. Replace `my-server` with your own alias or `user@host`.

```sh
python -m client --ssh my-server
```

This opens the desktop viewer for the default profile at `~/.hermes/plugin-data/hermes-tiny-tv/status.json`. Add `--port COM12` for a TV on that serial port.

For a named profile, Docker bind mount or read-only export, pass the path **as seen by the SSH account**. It must start with `/` or `~/` and end with `/plugin-data/hermes-tiny-tv/status.json`. For the `tinytest` profile, see the [Windows example](docs/install.md#5-check-the-viewer).

```sh
python -m client --ssh my-server --status /srv/hermes/plugin-data/hermes-tiny-tv/status.json
```

Keep the two clocks in sync. If the viewer stays offline, check host trust, SSH authentication and the file's location and permissions. Do not grant access to the entire profile just to read the display status. See [connection behavior](docs/architecture.md#optional-ssh-connection).

## Turn on the bell in Telegram

Configure one Telegram ID in `allowed_senders`. **Send bell commands in that account's private chat with the bot.** If you normally use a group topic, open the bot's profile and start a private chat. Groups and their topics cannot display your report list or change the bell. The bell starts off. Read the [data access notes](docs/architecture.md#scheduled-reports) before enabling it.

| Send | What happens |
| --- | --- |
| `/tvbell on` | Start watching new scheduled reports. Ignore reports already in the index. |
| `/tvbell` | Check the count and whether the local index is available. |
| `/tvseen` | Reply to one report to acknowledge that message. Send the command on its own while idle to open a picker. |
| `/tvseen_all` | Clear every notification the plugin has already tracked, including ones you missed. |
| `/tvbell off` | Stop watching and remove the plugin's bell data. Activity still works. |

**Skip the typing.** In the bot’s private chat, tap **Menu → /tvseen**. If the buttons are numbered, match the number to the title in the current list. The newest message appears first. Choose **Cancel** to keep all alerts.

When the bot is busy or the picker is unavailable, use Telegram’s **Reply** on the original report and send `/tvseen`. Replying again to the same report leaves the other alerts alone.

If the command is missing, tap the highlighted `/tvseen` in the bot's reply to `/tvbell on`. Pin that reply for next time, or [add the command to the Telegram menu](docs/install.md#telegram-command-menu). You can always type `/tvseen`.

The screen counts **distinct pending titles**. Two messages called “Morning briefing” share one slot. The picker lists individual messages that Hermes can still identify in its local index, newest first. A reply acknowledges only that message, so the bell stays lit if another part or a later briefing is pending. Use `/tvseen_all` only after reviewing everything. Opening the chat leaves the count unchanged.

> **Proposal for Hermes · Clear the bell when a report is read**
>
> Could Hermes pass read receipts to plugins when a messaging platform provides them? Tiny TV could then clear each notification as you read the corresponding report.
>
> The [Telegram Bot API](https://core.telegram.org/bots/api#update) doesn’t send read receipts for private bot chats. Could Hermes let plugins add a **Mark as read** button to each scheduled report instead? One tap would clear that alert without typing a command.

| Display | Pending titles |
| --- | --- |
| No bell on a live screen | None, or alerts are off |
| Gold bell with a steady white digit | 1 to 9 |
| Gold bell with a pulsing red 9 | 10 or more |

The digit stays in the same place. The red 9 fades and brightens once every 2.4 seconds. It stays visible throughout. The text reply to `/tvbell` uses `9+` for the same range.

Use Hermes' standard wrapped cron reports. A scheduled run alone does not light the bell. Silent runs, custom unwrapped messages and deliveries without a local marker are invisible to the plugin.

To try it, follow the [one-report check](docs/verification.md#check-one-scheduled-report). You can leave the TV on STANDBY while you wait.

## Stop the viewer or remove the plugin

Close the preview window or press Ctrl+C in the USB viewer's terminal to release the port. This leaves the gateway running. To stop alerts and remove the saved bell state, send `/tvbell off` in the same Telegram DM while the plugin is still active.

For a [CLI-managed installation](https://hermesagent.com/docs/user-guide/cli), use the same profile you chose during setup. The examples below target the test profile. If you used a different name, replace `tinytest` with that name. Choose one action.

| Goal | Command |
| --- | --- |
| Disable the plugin and keep it installed | `hermes -p tinytest plugins disable hermes-tiny-tv` |
| Uninstall the plugin from this profile | `hermes -p tinytest plugins remove hermes-tiny-tv` |

Back up your theme outside the installation directory before uninstalling. Follow the CLI's reload instructions for the selected profile. Neither command changes the TV firmware.

## Background activity and privacy

The plugin follows requests from allowed Telegram senders, including requests in group topics that reach Hermes. Bell controls and the report list are available only in the configured owner's private chat. The snapshot contains the format version, state name, timestamp and an optional capped count. Messages, tool arguments, results and chat IDs stay out of it. Restrict read access to people who may see activity, timing and the report count.

The gateway sends incoming events to a reply hook before authorization. The hook recognizes `/tvseen` replies in the configured private chat. Only the authorized command can change the count. Hermes displays the selected chat’s pending titles and message numbers in the picker. With the bell on, the plugin parses the shared local Hermes reply index, which can contain excerpts and attachment paths from other chats in this profile. It filters for the owner's Telegram cron markers. Only hashed identifiers and report title hashes are saved in the private bell file. Keep this file private and away from the viewer.

Each enabled gateway activation with a valid sender list runs one background thread. It updates the file on changes and every four seconds until cleanup. The gateway plugin makes no network requests. The separate viewer reads the selected snapshot and theme files and can open the specified serial port. Only `--ssh` launches OpenSSH and sends a read-only Python program to the selected server over its standard input. The viewer stores no credentials and collects no telemetry.

See [architecture](docs/architecture.md) for overlapping calls and timeouts, [themes](docs/themes.md) for captions and artwork, and the [changelog](CHANGELOG.md) for release status.

## License

The [MIT License](LICENSE) covers the original Hermes Tiny TV code and documentation. Copyright (c) 2026 MrRosc.

The license excludes personal theme artwork and third-party projects, including [GrenkaGenka's display firmware](https://github.com/GrenkaGenka/esp32_lcd) and [browser controller](https://github.com/GrenkaGenka/espdisp-web). Check the terms for those projects and any images you plan to share.

<details>
<summary>🎮 Still wondering about the Game Boy?</summary>

<p>Your 240 × 240 Tiny TV has <strong>2.5 times as many pixels</strong> as the <a href="https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Game-Boy/Game-Boy-627031.html">original Game Boy</a> (160 × 144).</p>

<p><code>57,600 ÷ 23,040 = 2.5</code></p>
</details>
