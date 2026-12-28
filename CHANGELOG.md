# Changelog

## Hermes Tiny TV 0.1.0-alpha.7 development preview

- **Changed command:** Reply to one scheduled report with `/tvseen`. Send it on its own to pick a message when idle. Canceling leaves the bell unchanged. Use `/tvseen_all` for the previous clear-all behavior.
- Keep distinct message references across restarts. The TV still counts distinct titles and pulses a red 9 above nine titles. Repeated titles and split deliveries have separate message entries.
- Preserve older alerts that lack a message reference until a full clear. The new private bell file uses format 2. Save the previous file before upgrading a live profile. See [migration and rollback](docs/architecture.md#bell-state-upgrades).

## Hermes Tiny TV 0.1.0-alpha.6 development preview

- Hold DONE and ERROR for two seconds after the TV acknowledges the first frame. This keeps the final picture visible even when a status update arrives late. New activity or a lost connection takes priority. Bell updates do not restart the timer.
- Add [hardware test results](docs/verification.md#tested-setup) and a [one-report check](docs/verification.md#check-one-scheduled-report) for the Telegram bell.
- Adopt the [MIT License](LICENSE) for the original code and documentation. Personal artwork and third-party projects remain outside its scope.

## Hermes Tiny TV 0.1.0-alpha.5 development preview

- Move the bell and its count down 5 pixels for displays that sit below eye level. Keep the captioned artwork in place and preserve the red pulse at ten or more reports.
- Document automatic image fitting and test wide, tall and nearly square custom artwork with captions on and off.

## Hermes Tiny TV 0.1.0-alpha.4 development preview

- Follow a remote gateway with [an existing OpenSSH alias](README.md#if-hermes-runs-on-a-server). No extra Python package or server daemon is required.
- Validate the status on both computers and keep the gateway timestamp. Discard stale frames and reconnect after a dropped connection.
- Exercise the reader in a local subprocess and include a synthetic 17-frame sequence for an isolated gateway test.

## Hermes Tiny TV 0.1.0-alpha.3 development preview

- Keep a single digit beside the picture. Exactly nine stays white. Ten or more shows the same nine pulsing in red.
- Animate only the digit in the viewer. Use one JPEG quality across the pulse to keep the rest of the image steady. No change to the gateway data format or the firmware.
- Show the transition in the 18-second demo. Verify all 204 state and badge combinations with `--check`.

## Hermes Tiny TV 0.1.0-alpha.2 development preview

- Show a gold bell and a count alongside all 12 states in the viewer and on USB.
- Enable [scheduled report alerts](README.md#turn-on-the-bell-in-telegram) in the owner's Telegram DM with `/tvbell on`. Clear observed titles with `/tvseen` and turn alerts off with `/tvbell off`.
- Group repeated or multipart reports by title until acknowledgment. Keep the count across restarts. The adapter relies on the local Hermes 1.1.1 reply index and has no automatic read receipts.
- Include sample counts in the offline demo and check all 132 JPEG variants. The gateway and viewer dependencies are unchanged.

## Hermes Tiny TV 0.1.0-alpha.1 development preview

- Track 12 Telegram activity states using Hermes SDK hooks and an explicit sender list.
- Publish a small, expiring [status snapshot](docs/architecture.md) for a local viewer.
- Preview activity in a desktop window, inspect the full grid or run an 18-second demo.
- Customize [artwork and captions](docs/themes.md) with local PNG, JPEG and JSON files.
- Send 240 × 240 JPEG frames over ESPD v2 USB and reconnect to the selected port in live mode.
- Document the [reference hardware](docs/hardware.md) and both GrenkaGenka projects.

Automated tests cover the SDK TestHost and a simulated display. See the [verification checklist](docs/verification.md) for installed-gateway and physical-device checks.
