# How a Telegram turn reaches the TV

The Hermes gateway runs the plugin. A separate Python viewer reads the snapshot locally or over SSH and draws a desktop window or sends JPEG frames to the selected USB device. The gateway can keep working while the viewer is closed or the TV is unplugged.

## Which activity wins

1. [Gateway hooks](../__init__.py) activate a writer only in the gateway role with at least one valid sender in `allowed_senders`. A top-level Telegram turn needs an allowed sender, a session ID and a turn ID. A new authorized turn in the same session replaces the previous one.
2. [Activity tracking](../hermes_tiny_tv/events.py) matches tool events to the current session and turn, then tracks each call by ID. The most recently active session takes priority. Within it, the newest open call determines the [caption](themes.md).
3. When a call finishes, the previous open call becomes visible. If none remain, the screen returns to THINKING. An intermediate tool failure can still lead to a completed turn.
4. When the last turn ends, the gateway publishes DONE or ERROR for up to two seconds. An interruption returns directly to STANDBY. A turn expires after six hours without matching activity.

For example, a search can start while a delegated task is still running. The TV switches from WAITING to SEARCHING and back to WAITING when the search ends. Brief transitions can be skipped because the viewer reads the latest state.

## The snapshot

A background thread writes `status.json` in the active plugin's data directory. It replaces the file atomically on changes and refreshes it every four seconds. On shutdown it attempts to write STANDBY. A sample record looks like this.

```json
{"v":1,"state":"searching","updated_ms":1700000000000}
```

The writer keeps this version 1 format when the count is zero. With pending reports it adds one field and uses version 2. Update the viewer before enabling alerts. An older viewer will reject version 2.

```json
{"v":2,"state":"searching","updated_ms":1700000000000,"pending":3}
```

`updated_ms` is Unix time in milliseconds. Both examples have expired. The [reader](../hermes_tiny_tv/reader.py) checks the exact fields for each version, a known state and at most 160 bytes. Version 2 requires an integer count from 1 through 10, where 10 means 9+. The reader rejects records aged 13 seconds or older and timestamps more than one second in the future. After two seconds DONE or ERROR returns to STANDBY with the same count. A missing or rejected snapshot produces offline standby with no badge. The next fresh snapshot restores the current count.

## Scheduled reports

The [bell adapter](../hermes_tiny_tv/bell.py) runs with the plugin on the gateway computer, either in the gateway process or in the separate plugin host. It requires exactly one allowed sender. Commands require that person’s Telegram DM. Direct acknowledgments can run during a turn. The picker opens only when the display has no active turn. Without opt-in the plugin never checks the shared reply index.

1. On `/tvbell on`, remember existing markers so old reports stay quiet. A fresh profile with a missing index starts with an empty baseline.
2. The writer checks for file changes about once a second and on activity. It reads the profile's `state/rich_sent_index.json` locally. Parsing loads the whole JSON object, including any excerpts and media paths from other conversations. The adapter uses only the owner's Telegram message keys and standard `cron_delivery` markers. It never edits the index.
3. A new marker adds its scoped message key and title as hashes. The display counts distinct titles. The wire count stops at 10, while the private file can track 1,000 messages. If that queue fills, the adapter retries deferred markers while they remain in the Hermes index.
4. An explicit reply with `/tvseen` acknowledges one tracked message. The pre-authorization hook can see incoming text and routing metadata. It detects a narrow command pattern in the configured DM, passes a hashed message reference to the slash command and changes no state. The command checks its authenticated Telegram origin, owner and pending keys separately. A reference never grants permission.
5. A bare `/tvseen` asks Hermes to show five pending messages at a time. The picker reads titles, Telegram message numbers and available index timestamps locally. The displayed UTC time is the index update time. Hermes can display and retain these labels in the chat. Only entries still identifiable in the index appear. Canceling, a timeout or an unknown target clears nothing. The handler releases the state lock before asking and validates the selected key against current state.
6. `/tvseen_all` clears only already tracked entries. A new marker first observed after the command can light the bell again. Opening Telegram makes no change. `/tvbell off` removes the plugin's saved bell state.

Hermes 1.1.1 gives each chunk of a long report its own message ID. The marker carries the title but no unique delivery ID. Matching titles or timestamps cannot reliably identify one run. A single acknowledgment therefore leaves every other message pending, even if it shares the same title. A title disappears when its last pending message is acknowledged.

### Bell state upgrades

The plugin atomically saves `bell.json` in its data directory. Format 2 holds hashes of the owner, recent message keys, pending message-to-title mappings and any unmatched legacy titles. Predictable names and IDs can be guessed from hashes. Restrict access to this file. Only `status.json` belongs on the viewer side. The activity hooks ignore message bodies, tool arguments and results.

Before a live upgrade, stop the old writer during an agreed maintenance window and back up its private bell file together with the previous plugin and settings. Format 1 is accepted. Existing title-only alerts cannot safely be tied to specific messages. They survive upgrades and require `/tvseen_all` after review. The next state change writes format 2, which earlier gateways cannot read. If you roll back, stop the new writer first, preserve its latest file separately and restore the matching older file, code and settings. Recheck pending alerts in Telegram because a backup can predate new deliveries or acknowledgments.

This compatibility adapter depends on [Hermes 1.1.1 marker recording](https://github.com/NousResearch/hermes-agent/blob/4f19896848cf7d09d934ec99c12f1c2e6c7de6ec/gateway/inbound_reply_context.py) and its [bounded reply index](https://github.com/NousResearch/hermes-agent/blob/4f19896848cf7d09d934ec99c12f1c2e6c7de6ec/gateway/rich_sent_store.py). This is an internal format. A partial send can leave a marker. Missing markers, disabled wrapping or entries evicted between checks can cause missed alerts. An older restored index can replay entries beyond the 1,000-key history. The adapter rejects indexes over 8 MiB or 1,000 entries. On read failure it keeps the last known count and flags the issue in `/tvbell`. Verify the behavior after upgrading Hermes.

## What runs on the display computer

The [viewer](../client/viewer.py) loads [local artwork](themes.md) once. The desktop preview uses Tk. The [USB adapter](../client/espd.py) checks the board's capabilities, encodes each state under its JPEG limit and waits for a matching acknowledgment for each frame.

The USB viewer gives a live DONE or ERROR frame two seconds on screen from its first board acknowledgment before switching to online STANDBY. This keeps a late frame readable. A new activity or lost connection takes priority immediately. The bell can change, pulse or clear during this interval without extending it. The viewer discards the timer on disconnect. The desktop preview and timed demo keep their original timing.

When the count reaches ten, the viewer keeps the shape and position of the 9 and pulses its color through seven shades of red. It uses a local monotonic clock and a 2.4-second cycle. No extra gateway events are needed. For USB the viewer caches one set of seven full JPEGs for the active picture, encoded at the same quality. It sends at most five pulse updates per second and skips missed steps on slow devices. A cleared or stale snapshot stops the pulse.

While the picture stays the same, the viewer pings the board about every three seconds and refreshes the frame every 30 seconds. In live mode it retries the same port after a connection failure and reads the latest state after reconnecting. See the [hardware guide](hardware.md) for setup and diagnostics.

## Optional SSH connection

The [viewer transport](../client/remote.py) starts the system OpenSSH client only for `--ssh`. Use a trusted, preconfigured alias or a simple `user@host`. The viewer requires a known host key, disables forwarding and prompts, and opens no listener. OpenSSH uses your normal authentication settings. The remote command is fixed at `python3 -I -B -S -`. It runs the [read-only decoder](../hermes_tiny_tv/reader.py) from standard input for this connection. Nothing is installed on the server.

The reader samples the file every 200 ms and sends changes and a four-second heartbeat. It accepts only a regular status file with the expected fields. Unknown fields, duplicate keys, invalid counters and expired snapshots produce an offline marker. The receiver validates each line again against its own clock. The original timestamp survives the transfer. If a connection fails, the viewer clears its in-memory snapshot and retries with delays from one to 30 seconds. It never queues stale frames. A silent stream times out after 13 seconds.

For Docker, select a path readable by the SSH account on the host. An internal container path may be invisible outside the container. Keep a separate read-only status export when the profile is private. The viewer needs no Docker permissions. Git carries source and documentation only.

### Optional status-only SSH key

The default viewer sends Python over standard input. A client choosing to read one file does not limit the rights of its SSH account. If you already have a working connection, leave it in place while reviewing the policy. The following design is for administrators who want to limit a **dedicated viewer key**. The kit makes no account or SSH changes.

1. Have a trusted process on the host publish only the validated snapshot to a separate directory such as `/srv/tiny-tv/plugin-data/hermes-tiny-tv/`. Preserve the original `updated_ms`. Replace the export atomically on each update. Reopen the source by path. The plugin replaces its file, so a single-file bind mount or a permission grant on the current file can go stale.
2. Use a dedicated unprivileged account with read-only access to the export. Keep the Hermes profile, reply index, bell data, credentials, Docker and sudo out of reach. The reader, wrapper, authorization file and their parent directories must be controlled by the administrator.
3. Use [OpenSSH key restrictions](https://man.openbsd.org/sshd.8) with `restrict` and a forced `command` that runs only the fixed server reader. The account must have no unrestricted login route. Forcing `python3 -` would let the client supply a program. Ignore both stdin and `SSH_ORIGINAL_COMMAND` and use an administrator-chosen path instead.

For example, the administrator can place a reviewed copy of [reader.py](../hermes_tiny_tv/reader.py) at `/opt/tiny-tv/reader.py`. A fixed wrapper at `/opt/tiny-tv/serve.py` can use it as follows.

```python
from pathlib import Path
from runpy import run_path

reader = run_path("/opt/tiny-tv/reader.py")
reader["serve"](Path("/srv/tiny-tv/plugin-data/hermes-tiny-tv/status.json"))
```

The forced command for this example is `/usr/bin/python3 -I -B -S /opt/tiny-tv/serve.py`. Verify the local interpreter path first. This mode ignores the path in the client's request. Use one key and one export per bot. The standard unforced connection still uses the path in `--status`.

Before relying on the restriction, verify that the dedicated key can receive valid changes, has no shell or forwarding access and cannot select another file. Pause only the test export. The viewer should become Offline once the original timestamp is 13 seconds old and resume on a fresh update. The local reader test covers the output format. Verify SSH enforcement on the actual host before use.
