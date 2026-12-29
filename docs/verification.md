# Verifying Hermes Tiny TV

Run commands from the repository root. The automated suite uses synthetic events, temporary directories and a simulated display. It needs no Telegram account, gateway credentials or USB device.

## Tested setup

On 28 and 29 December 2026 a Windows computer drove one preflashed ST7789 240 × 240 display over USB. The device reported espdisp 0.8 and a 24,576-byte JPEG limit. A local test harness used a native Windows serial adapter and read the gateway snapshot over SSH. The private theme, connection details and test harness are outside this repository.

### Alpha.7 R2 results

On 29 December 2026 the gateway and viewer used the alpha.7 source at `dec342632891dcb4a5f60270b740a082d11dacd0`. The live trials used the configured owner's private Telegram chat and real scheduled reports with different titles.

| Action | Observed result |
| --- | --- |
| Open the picker with two pending reports and choose Cancel | Both reports stayed pending. The bot confirmed that it cleared nothing. |
| Reply to report A with `/tvseen` | The TV changed from 2 to 1. The reader verified that only B remained. Repeating the reply to A left B pending. |
| Select B in the picker | The first trial timed out before this step. A second run verified the same pending B and resumed at 1. The owner selected the only report listed and saw the bell disappear. A fresh snapshot confirmed zero. |
| Use `/tvseen_all` with a new pair | The TV acknowledged 0 → 1 → 2 → 0. Telegram confirmed that all tracked notifications were cleared. A later heartbeat confirmed zero. The board acknowledged 31 frames and replied to PING. |
| Send a bell command in a group topic | The bot required the owner's private chat. The group received no list of report titles. |

The normal Windows viewer recovered with a live SSH connection and a USB acknowledgment after each run, including the timeout. The paired trials did not cover a shared title, a delivery after the bulk clear, a second display or a clean firmware build.

**Separate installation checks.** The offline Git bundle installed in two disposable Linux profiles, one in `in_process` mode and one in `host` mode. Both passed activation, quiet defaults, sender checks, heartbeat updates, simulated activity, bell commands and cleanup. A separate test profile exercised upgrade, rollback and reactivation. These checks used synthetic input. The exact shell walkthrough below used the earlier alpha.6 kit.

### GitHub source and offline installation

On 29 December 2026, we cloned the private GitHub repository on Windows. The default branch was still on alpha.6. A Linux container with networking disabled received the reviewed Git history and installed both alpha.7 revisions from a local Git URL with activation deferred.

| Profile | Installed revision | Result |
| --- | --- | --- |
| In-process | `dec342632891dcb4a5f60270b740a082d11dacd0` | Offline R2 source verified |
| Separate plugin host | `09c8ecec963a778e19f0eaf4fbc06efe67f055a8` | Source selected by the GitHub guide verified |

For each profile the test checked the recorded commit and 42 tracked files, enabled the plugin, verified quiet defaults, configured a test sender and exercised activity and notification commands with synthetic input. Both profiles unloaded cleanly. The temporary container was removed. The running gateway stayed unchanged.

The first attempt relied on a Git URL rewrite that Hermes ignores during installation. The successful run passed the local URL explicitly. The test separately verified that Hermes expands the repository shorthand to the expected GitHub URL. **A direct HTTPS install by Hermes still needs testing.**

### Earlier alpha.5 and alpha.6 results

| Test | Observed result |
| --- | --- |
| Live Telegram turn on alpha.5 | The board acknowledged 12 frames, including THINKING, SEARCHING, CODING, WORKING, DONE and STANDBY. The last two acknowledgments were only 0.2 seconds apart. |
| One wrapped scheduled report on alpha.5 | The report was already pending when the viewer started. The TV showed a bell with 1 on STANDBY. After `/tvseen`, the bell disappeared and a fresh snapshot confirmed zero. |
| USB viewer with the two-second hold | Local samples requested STANDBY immediately after each final frame. The viewer waited 2.019 seconds after the DONE acknowledgment and 2.020 seconds after the ERROR acknowledgment before sending STANDBY. The board acknowledged all seven frames. |
| Stock alpha.6 viewer on the same TV | A fresh Windows environment installed Pillow 12.3.0 and pySerial 3.5. The USB demo exited successfully in 18.4 seconds including startup. The original viewer resumed and received a USB acknowledgment. |
| Live alpha.6 viewer with the alpha.5 gateway | The TV acknowledged 20 frames, including THINKING, REVIEWING, WORKING, SEARCHING, DONE and STANDBY. The viewer sent STANDBY 2.017 seconds after the first DONE acknowledgment. |
| New report during the same live run | The bell count started at zero, reached one on STANDBY and returned to zero after `/tvseen`. A fresh heartbeat confirmed zero. The owner saw the bell appear and disappear. The board replied to PING, and the original viewer resumed with a live SSH connection and a new USB acknowledgment. |
| Alpha.6 in two fresh Hermes profiles | On 29 December 2026 the local Git bundle installed at the pinned revision in both the default in-process mode and the separate plugin host. Both passed the fresh profile checks. |
| Offline guide on Linux | In a separate in-process run, the six commands in G1, G2A and G3 created a fresh profile, installed the pinned source with activation deferred, then enabled it and set one test sender. |

The timing test used a simulated error. The stock USB demo used sample counts. The alpha.6 viewer trial used real Telegram activity and viewer commit `31d00a3754672a1b88d74ef00c3ffd871e2cdc82`. All six gateway Python files matched the installed alpha.5 package byte for byte. The gateway kept its alpha.5 manifest throughout that trial.

### Fresh profile results

The CLI installed commit `31d00a3754672a1b88d74ef00c3ffd871e2cdc82` from a local Git URL inside a networkless container. Both installations matched the 38 tracked files in the source ZIP for that commit. The test kit also contains newer documentation for the viewer and a separate Git bundle for installation. The test verified the installation pin, enabled state and readback of a single allowed sender. The [installation guide](install.md) describes those commands.

The alpha.6 gateway plugin manager registered both bell commands. With an empty sender list, a simulated request produced no status file. With a configured sender, two standby updates had increasing timestamps. An unauthorized sender left the display idle. An authorized test turn passed through THINKING, SEARCHING, THINKING, DONE and STANDBY. Unloading removed both commands and stopped the writer.

The lab used synthetic events. It did not contact Telegram, GitHub or a USB device. A live run with both components installed as alpha.6, a second computer and display, and a clean firmware build remain unverified.

### Offline guide rehearsal

On 29 December 2026 a disposable Linux container ran the shell commands from [INSTALL_FOR_AI.md](../INSTALL_FOR_AI.md) using the Hermes CLI in its default `in_process` mode. The only substitution was a synthetic numeric sender ID. The container had no network access and no production profile mounted.

| Step | Evidence |
| --- | --- |
| G1 | Hermes created a new profile with no Tiny TV installation. |
| G2A | The script rejected a corrupted bundle, a mismatched revision and an existing checkout. The valid bundle restored two commits. The checkout, installed files and recorded revision matched the pin above. The plugin remained inactive. |
| G3 | Hermes listed alpha.6 as enabled. An empty sender list produced no output. With one configured sender, two standby heartbeats advanced, an unrelated sender left the screen idle and an authorized synthetic turn reached DONE and returned to STANDBY. |
| Cleanup | Unloading removed both commands and stopped the writer. The default profile had no Tiny TV installation or data. The test container disappeared and the running gateway retained its identity, start time and restart count. |

The exact shell rehearsal covered the local bundle only. The separate host-mode check used the Python CLI entry point. GitHub download, Telegram delivery and physical output were outside this run.

The tested `Hermes-Tiny-TV-0.1.0-alpha.6-Test-Kit.zip` was 146,412 bytes. Its SHA-256 was `50ac129b61b9807b32ac7246a1400775357cf9be93c4fb86ec5a5f6159c1ae4d`. This identifies the entire kit. G2A checks the smaller Git bundle inside it.

## Check one scheduled report

These steps require an alpha.7 gateway. On older versions `/tvseen` clears all pending notifications.

1. Use a test profile with one allowed sender. Start the live viewer and send `/tvbell on` in that sender's Telegram DM. Check `/tvbell` for a zero baseline. If reports are already pending, review them before clearing anything.
2. Ask Hermes to schedule one report in five minutes with a unique title, a fixed reply such as `BELL TEST OK`, no tools and standard response wrapping. Deliver it to the same DM. Review any approval request before the scheduled time.
3. Wait for a separate message headed `Cronjob Response: <title>`. The scheduling confirmation alone does not count. If the report is missing, check the job's status before scheduling a replacement.
4. With no other deliveries, `/tvbell` should report one pending title. Look for a bell and 1 on the TV. Reading the chat leaves the count unchanged.
5. Send `/tvseen` without replying and choose **Cancel**. Confirm the count remains one. Use Telegram's **Reply** on the actual report and send `/tvseen`. Verify that the bell disappears after that single-message report.

### Check two reports on alpha.7

1. Use the same disposable profile with no pending alerts. Arrange two short, wrapped reports with different titles. Confirm two distinct report messages and a steady 2.
2. Reply to the first report with `/tvseen`. Expect 1. Reply again to the same message. Expect no change.
3. Open the picker with `/tvseen` while idle. Check the remaining title. Cancel and verify 1, then repeat and select the report. Expect 0.
4. With two new reports in a quiet test profile, review both and check that nothing else is pending. Send `/tvseen_all` once. Expect 2 to change directly to 0. This command clears every report tracked when it runs. Confirm a later arrival lights the bell again.
5. Repeat with two reports sharing a title. Both messages must be selectable, even though the TV shows 1. Acknowledging either one must leave the other pending. Use a fresh snapshot to confirm each transition.

## 1. Check the viewer and SDK hooks

Use a Python 3.11+ development environment with PyYAML and the [Hermes Agent v1.1.1 SDK](https://github.com/NousResearch/hermes-agent/tree/v1.1.1/hermes_sdk) on its import path. If using a checkout, add its root to `PYTHONPATH`.

```sh
python -m pip install -r client/requirements-preview.txt
python -B -c "from hermes_sdk.testing import TestHost"
python -B -m unittest discover -s tests -v
python -B -m client --check
```

Require a successful import and passing tests with no SDK skips. The offline image check prints the largest of 17 variants for each of 12 states. All 204 JPEGs must fit within 24,576 bytes each. The integration test passes synthetic Telegram events through TestHost, a snapshot file, JPEG rendering and the ESPD packet codec. A run without the SDK covers only the core and viewer.

For a visual check, run `python -m client --grid` and `python -m client --demo` on a computer with Tk. Repeat with a [local theme](themes.md). Verify that each caption fits below the picture and that WAITING is distinct from STANDBY.

## 2. Check the package with the Hermes CLI

Use a clean development checkout and a full Hermes installation. Follow the [Python SDK guide](https://hermesagent.com/docs/developer-guide/plugins/sdk-guide). The first command can rewrite [plugin.yaml](../plugin.yaml). Review the diff before committing changes.

```sh
hermes plugins manifest .
hermes plugins manifest . --check
hermes plugins validate . --require-sdk
hermes plugins validate . --install-deps
```

Review all warnings. Repeat the read-only manifest check and validation commands against the exact commit proposed for publication.

## 3. Exercise an isolated gateway and a real TV

These checks require a separate test environment. Never point a second viewer at an active serial port.

| Test | Expected result |
| --- | --- |
| Load and unload the plugin in a test profile | No writer runs with an empty sender list. With [a valid configuration](../README.md), the gateway writes a fresh standby snapshot. Cleanup stops the writer. |
| Send allowed and disallowed Telegram requests | Only authorized top-level turns drive the display. Verify that the gateway supplies stable sender, session, turn and call IDs. |
| Run overlapping tools, cancel a turn and switch profiles | [Activity selection](architecture.md) follows matching IDs. Cancellation produces no DONE signal. Profiles stay separate. |
| Observe a late DONE or ERROR frame on USB | Online standby waits until two seconds after the first board acknowledgment. A bell change updates immediately. A new activity or offline signal overrides the final picture. |
| Include distinctive test text in a message, tool call and result | No test text or IDs appear in the snapshot or viewer logs. |
| With one configured user, send `/tvbell on` in the owner's DM | Existing markers stay quiet. Another user or a group cannot change the setting. |
| Send two different wrapped cron reports to that DM, one in several parts | The count reaches two. An ordinary message, a silent run and another user's report leave it unchanged. Inspect only synthetic test data. |
| Restart the test gateway and open the owner's chat | The count returns on a fresh snapshot and remains until acknowledged. |
| Accumulate nine distinct titles and then a tenth | The white 9 turns red in place. Check two pulse cycles and a USB reconnect. The bell, portrait and caption stay steady. No late animation frames appear after acknowledgment. |
| Reply to the only pending message with `/tvseen` during a long search, then restart | A recognized reply clears that message without canceling the search. If reply routing is unavailable, the count stays unchanged. Cleared items stay cleared. A new delivery can light the bell again. |
| Send `/tvbell off` | The private bell file disappears. The plugin stops consulting the reply index. The 12 states continue to work. |
| Pause the writer or interrupt file access | A stale record goes offline after 13 seconds. New snapshots restore live mode. |
| Start the viewer with [an SSH alias](../README.md#if-hermes-runs-on-a-server), then interrupt the link | The badge disappears when the stream closes or expires. After reconnecting, only the newest state appears. Verify that both computers have synchronized clocks. |
| With a disposable profile, remove the snapshot or add an unexpected field | The remote reader returns an offline marker. It must never send the extra field or update the gateway timestamp. |
| Follow the [USB guide](hardware.md) on a clean board | The 12-state demo fits the panel. Live mode recovers the latest state after unplugging, sleep and reconnection on the same port. |
| Place the display on a desk below eye level and watch the demo from a normal seated position | The entire bell and digit are visible above the caption. Check a custom picture with and without captions. All four edges of the picture remain visible. |

Repeat the gateway checks in process and with host isolation. Repeat viewer setup on a fresh Windows account. Record the tested versions and unresolved failures before release.

## 4. Prepare a catalog submission

- Review the [Hermes catalog rules](https://hermesagent.com/docs/developer-guide/plugins/catalog-submission), source licensing, artwork permissions and disclosures for background activity and file access.
- Inspect the proposed public tree and screenshots for private artwork, profiles, logs, credentials, identifiers and local paths. Recheck both upstream credits in the [hardware guide](hardware.md).
- Pin the tested public repository commit by its full SHA in `plugin-catalog/hermes-tiny-tv.yaml` in a pull request to [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent). Match the manifest version and include screenshots and behavior disclosures.
- Track automated checks and maintainer review separately. An accepted catalog entry is a separate milestone from publishing the source.
