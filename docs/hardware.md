# Connecting a 240 × 240 TV

The reference setup uses an **ESP32-C3 SuperMini**, its native USB Serial/JTAG port, a data-capable USB cable and an **ST7789 240 × 240 SPI** panel. A bare ESP32 or a display with the same dimensions alone cannot establish compatibility. The board must run firmware that speaks ESPD v2 and accepts full 240 × 240 JPEG frames.

| Setup | What to expect |
| --- | --- |
| Desktop preview with Tk | Try the demo and your own theme without a TV. |
| Preflashed ST7789 240 × 240, espdisp 0.8 | [One physical setup](verification.md#tested-setup) passed the USB activity and bell tests. Keep the working firmware. |
| Another 240 × 240 ESPD v2 receiver | Check the JPEG capability and payload limit, then run the USB demo. Compatibility is unverified. |
| Bare board or another resolution | A bare board needs matching display hardware and firmware. The viewer only sends 240 × 240 frames. |

## GrenkaGenka's display projects

| Project | Role |
| --- | --- |
| [GrenkaGenka/esp32_lcd](https://github.com/GrenkaGenka/esp32_lcd) | Firmware for the board. Select [c3-st7789-240](https://github.com/GrenkaGenka/esp32_lcd/tree/c3-st7789-240) for this panel. The [main build configuration](https://github.com/GrenkaGenka/esp32_lcd/blob/main/platformio.ini) targets ESP32-C6. |
| [GrenkaGenka/espdisp-web](https://github.com/GrenkaGenka/espdisp-web) | Companion browser interface and [ESPD v2 protocol documentation](https://github.com/GrenkaGenka/espdisp-web/blob/main/docs/protocol.md). You can test the board there separately. Disconnect the browser before using the Python viewer. |

## If the board already runs espdisp

Keep the working firmware. Identify the serial port and close any browser session, terminal or other viewer using that port. The [reference firmware](https://github.com/GrenkaGenka/esp32_lcd/blob/e9c993c52cf7d5616363a7446ab5b856a209a1a9/src/app/espdisp_main.cpp) can switch off the board's Wi-Fi radio when it receives a USB `HELLO`. Only connect to a device you have identified.

Run these commands from the Hermes Tiny TV repository root on the computer attached to the TV. Replace `COM12` with the actual port, such as `/dev/ttyACM0` on Linux.

```sh
python -m pip install -r client/requirements.txt
python -m client --check
python -m client --demo --port COM12
```

The offline check lists the largest JPEG size for each of 12 captions across 17 variants. The demo should show all 12 captions in 18 seconds. Check that the steady white 9 turns into a pulsing red 9 and the sample bell clears during the final STANDBY frame. To use your artwork, add `--theme private/theme` to both client commands. See [theme options](themes.md).

To follow a gateway, supply the real path to its [local snapshot](architecture.md).

```sh
python -m client --status /path/to/status.json --port COM12
```

Leave the viewer running, unplug the TV, change the activity and reconnect. The viewer should show the newest state when the same port returns. If the OS assigns a different port, stop the viewer with Ctrl+C and specify the new port. The standalone demo exits on a connection error.

## If you are building a TV

The reference for this guide is [firmware revision e9c993c](https://github.com/GrenkaGenka/esp32_lcd/tree/e9c993c52cf7d5616363a7446ab5b856a209a1a9). Review the source for your exact board and panel before wiring or flashing.

**Check the SDA/MOSI wire first.** The [wiring notes](https://github.com/GrenkaGenka/esp32_lcd/blob/e9c993c52cf7d5616363a7446ab5b856a209a1a9/docs/c3_st7789.md) describe GPIO5. The [compiled pin definition](https://github.com/GrenkaGenka/esp32_lcd/blob/e9c993c52cf7d5616363a7446ab5b856a209a1a9/include/board_pins.h) sets `PIN_TFT_MOSI` to **GPIO7**. Match the physical connection to the firmware you actually build. A USB handshake cannot verify this wire.

- Check the panel's chip select pin. The seven-pin configuration has no external CS and uses SPI mode 3. The eight-pin variant uses `-DST7789_HAS_CS`, GPIO10 and SPI mode 0.
- Inspect [platformio.ini](https://github.com/GrenkaGenka/esp32_lcd/blob/e9c993c52cf7d5616363a7446ab5b856a209a1a9/platformio.ini) in the firmware repository. The `espdisp` environment receives frames. The `disptest` environment runs panel diagnostics. Check the upload port before following upstream build instructions.
- Hermes Tiny TV handles display output only. Firmware setup is a separate step. A clean-board test of this preview is still pending.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| No matching `CAPS` | Confirm the data cable, port ownership and firmware environment. The viewer sends `HELLO` and requires an ESPD v2 capabilities reply. |
| Unsupported size or encoding | The reply must advertise 240 × 240 and JPEG support. The 480 × 320 option in the browser interface is outside this viewer's scope. |
| A JPEG exceeds the limit | Simplify the image. The offline check uses 24,576 bytes. The viewer encodes all 12 frames against the actual limit reported by the board. |
| No matching frame `ACK` | Check the connection and firmware. The viewer expects a successful acknowledgment with the same frame ID. |
| The display stays on STANDBY | Open the viewer with `--status` and no `--port`. **Offline** points to an unreadable, invalid or expired file. **Live** indicates a valid snapshot. Check the sender list and gateway events next. |
