# Yamabiko 山彦

An under-desk macropad with a big volume knob, an amber LCD, and simple controls.

Named for the yamabiko, the echo yokai: heard, rarely seen, answering sound with sound. It lives under the desk front edge, angled toward the user, so volume and media are a blind reach instead of a reach across the desk. No desk real estate used.

Sibling project to [Umiko](https://github.com/idorurez/umiko).

## Layout

One-line bar, about 153 x 50 mm front face:

- **Display:** EA DOGM128 amber LCD, 128x64, ST7565, SPI. Settings menu, action toasts, idle status.
- **Knob:** 24 mm, LED ring around it (about 32 mm outer). Turn for volume, press for speaker mute. Ring shows volume arc and mic state.
- **Keys:** prev / play-pause / next on the top row. Menu and a double-width mic mute key on the bottom row, mic in the corner where two case edges make it findable blind.
- **Case:** 3D-printed, sculpted wedge, tight margins, angled face. Under-desk mount is the primary use case; on-desk use is secondary.

![Layout M](docs/images/layout-m.png)

## Design principles

- Simple controls only. No invented keys to fill space.
- Blind operation first: mic is the critical key and must be findable and identifiable by touch.
- Local state only, no companion app required. The screen shows what the pad itself knows: toasts, settings, assumed mic state.
- Win/Mac mode lives in the on-device menu, not on a key.
- Matte finish. Amber is the signature color; red is reserved for mic-muted.

## Status

Early design. Layout and display are chosen; switch choice for blind search, wired vs wireless, mount method, encoder part, and controller are still open. See [docs/spec-notes.md](docs/spec-notes.md).

## License

To be decided, following the Umiko pattern (MIT case files, CERN-OHL-P v2 PCB, GPL-2.0 firmware) once those parts exist.
