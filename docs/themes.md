# Make a local theme

A theme is a folder of static PNG or JPEG files on the viewer computer. Start with one picture and add variations over time. No changes to the gateway are needed.

1. Create `private/theme` in the repository root. This folder is ignored by Git.
2. Save a square picture as `default.png`. Leave the caption out of the image if you want the viewer to draw it.
3. Add `searching.png` for a magnifying glass and `waiting.png` for a coffee break. Every other state will reuse the default picture with its own caption.
4. Run the checks below from the repository root. Restart the viewer after editing the theme.

```sh
python -m client --check --theme private/theme
python -m client --grid --theme private/theme
python -m client --demo --theme private/theme
```

The first command checks 204 JPEG frames against a 24,576-byte limit without opening a window. It prints the largest of 17 variants per state. These cover no bell, nine steady digits and seven brightness levels for a red 9. The grid shows static examples. The 18-second demo shows the pulse. All three commands work without a TV.

## State and filename reference

Use lowercase filenames. Each name accepts one of `.png`, `.jpg` or `.jpeg`. A matching image takes priority over the default. When neither exists, the viewer draws a colored caption on black.

| Example filename | Default caption | Trigger |
| --- | --- | --- |
| `standby.png` | STANDBY | Idle or stale status, or a `process` or `process_manage` call |
| `thinking.png` | THINKING | A turn is active without a tracked tool running |
| `coding.png` | CODING | `patch`, `apply_patch`, `write_file` or `execute_code` |
| `searching.png` | SEARCHING | `web_search`, `web_extract`, `browser_exec`, `search_files` or `session_search` |
| `working.png` | WORKING | `terminal` or any other unmapped tool |
| `waiting.png` | WAITING | A `delegate_task` call is in progress |
| `error.png` | ERROR | The gateway reports that the last active turn failed |
| `done.png` | DONE | The gateway reports that the last active turn completed |
| `checking.png` | CHECKING | `read_file` or `vision_analyze` |
| `asking.png` | ASKING | `clarify` |
| `reviewing.png` | REVIEWING | `skill_view` |
| `drafting.png` | DRAFTING | `todo` or `todo_list` |

Captions describe gateway events. DONE means the turn completed, even if a tool failed earlier. See [how overlapping calls are handled](architecture.md).

## Customize captions

Optionally save this as `theme.json` next to the images. This example changes two captions and keeps the other ten defaults.

```json
{
  "captions": true,
  "labels": {
    "searching": "LOOKING",
    "working": "RUNNING"
  }
}
```

- Use only `captions` and `labels`. Each label key is a state name without its extension. Use a single nonempty line of up to 48 printable characters. Long labels may still fail the fit check. Inspect the grid for missing glyphs.
- Start with a square PNG or JPEG of 240 × 240 pixels or larger for a sharp picture. Rectangular images work too. The viewer preserves proportions and fits the entire image without cropping. You can draw all the way to the edges.
- With captions enabled, the picture fits inside 188 × 188 pixels. The white caption sits below it. Transparent areas appear black. The picture and caption stay in place when the bell appears.
- The viewer reserves space for the bell and count automatically. They occupy a 26 × 46 pixel area along the right edge, starting 5 pixels below the top. You do not need to add margins to your image.
- Set `"captions": false` to use the full 240 × 240 area. With a bell visible, the viewer fits the picture inside 214 × 214 pixels to preserve every edge. Provide a picture for each state or a shared default.
- Each image must be a regular file of at most 16 MiB and 16,777,216 pixels. Animated and multi-frame files are rejected. The settings file is limited to 16 KiB.
- For USB output, the viewer tries baseline JPEG qualities 92, 82, 68, 48 and 28 in order until the frame fits the device's limit.

Keep personal art out of version control. Check redistribution rights before sharing a theme.
