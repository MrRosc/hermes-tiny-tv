# Verifying Hermes Tiny TV

Run commands from the repository root. The automated suite uses synthetic events, temporary directories and a simulated display. It needs no Telegram account, gateway credentials or USB device.

## Tested setup

On 28 December 2026 a Windows computer drove one preflashed ST7789 240 × 240 display over USB. The device reported espdisp 0.8 and a 24,576-byte JPEG limit. A local test harness used a native Windows serial adapter and read the gateway snapshot over SSH. The private theme, connection details and test harness are outside this repository.

| Test | Observed result |
| --- | --- |
| Live Telegram turn on alpha.5 | The board acknowledged 12 frames, including THINKING, SEARCHING, CODING, WORKING, DONE and STANDBY. The last two acknowledgments were only 0.2 seconds apart. |
| One wrapped scheduled report on alpha.5 | The report was already pending when the viewer started. The TV showed a bell with 1 on STANDBY. After `/tvseen`, the bell disappeared and a fresh snapshot confirmed zero. |
| USB viewer with the two-second hold | Local samples requested STANDBY immediately after each final frame. The viewer waited 2.019 seconds after the DONE acknowledgment and 2.020 seconds after the ERROR acknowledgment before sending STANDBY. The board acknowledged all seven frames. |

The timing test used a simulated error. These measurements describe USB traffic. A fresh installation using the public pySerial client, a second TV and a clean firmware build still need independent checks.

## Check one scheduled report

1. Use a test profile with one allowed sender. Start the live viewer and send `/tvbell on` in that sender's Telegram DM. Check `/tvbell` for a zero baseline. If reports are already pending, review them before clearing anything.
2. Ask Hermes to schedule one report in five minutes with a unique title, a fixed reply such as `BELL TEST OK`, no tools and standard response wrapping. Deliver it to the same DM. Review any approval request before the scheduled time.
3. Wait for a separate message headed `Cronjob Response: <title>`. The scheduling confirmation alone does not count. If the report is missing, check the job's status before scheduling a replacement.
4. With no other deliveries, `/tvbell` should report one pending title. Look for a bell and 1 on the TV. Reading the chat leaves the count unchanged.
5. Once you have reviewed all pending reports, send `/tvseen`. Check that the bell disappears and the count returns to zero. This command clears all observed titles.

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
| Send `/tvseen` during a long search, then restart | The badge disappears without canceling the search. Cleared items stay cleared. A new delivery can light the bell again. |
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
