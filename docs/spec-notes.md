# Yamabiko spec notes

Started 2026-12-09. Decisions so far, with open forks at the end.

## Requirements

- Macropad with a knob to control PC volume. Big knob is a minimum requirement, visibly larger than a keycap: 24 mm chosen.
- Simple controls: prev, play/pause toggle, next, mic mute, volume. No dedicated stop.
- Primary use case: attached underneath the desk front edge, angled face toward the user. Faster and closer than reaching across the desk, no desk surface used. On-desk use secondary.
- 3D-printed case, tight margins, sculpted rather than a flat slab.
- Mac and PC switching through a USB hub/KVM under consideration.

## Layout (winner: layout M, shrunk)

One-line bar, about 153 x 50 mm, 2 mm margins, 3 mm gaps.

- Left: EA DOGM128 module, 55 x 46 mm, viewing area 51 x 31 mm.
- Middle: 24 mm knob, LED ring about 32 mm outer diameter.
- Right, top row: prev, play/pause, next (18 mm caps, 19.05 mm pitch).
- Right, bottom row: menu (1u), mic mute (2u, bottom-right corner).

Rejected along the way: two-row layouts (ugly), centered 4-key bar (wasted vertical space), 8-key grid (too many invented functions to remember, blind row-confusion risk), stepped hug layout (looks like unrelated modules).

## Display

- EA DOGM128W-6 glass plus EA LED55x46-A amber backlight. 128x64, ST7565R controller, SPI, QMK has a driver for this controller.
- Sourcing: standard distributor part (DigiKey/Mouser), roughly $27 for glass plus backlight before shipping. Not available on AliExpress in this variant; no amber clone in this size class found there.
- Killed: small and large OLED, MAX7219 dot matrix, Flipper-size 1.4 inch LCD (sourcing is sketchy: bare COG, fine-pitch FPC, unstated controllers).
- Screen jobs, local state only, no companion app: settings menu, action toasts, idle status (OS mode, assumed mic state). No layer legend, no caps/num/scroll, no timers.
- True volume percent and now-playing title would need a host companion app over Raw HID. Scope rejected for now; the pad must work standalone. Companion remains a possible later upgrade.
- Screen UI direction: idle / toast / menu only. Dark pixels on amber. Inverted treatment reserved for menu selection and mic-muted toast. Minimal animation.

## LED ring

- Volume arc while turning, mic state color, speaker mute indication.
- Convention chosen: amber = mic live, red = mic muted.
- Brightness capped; it is a peripheral indicator under a desk, not a lamp.
- Note: without a companion app, mic state is assumed, not verified. The UI must not overclaim.

## Keys and blind operation

- Mic mute is the critical key: double-width, corner position, tactilely distinct cap, status LED.
- UX review flagged: row confusion is the main blind error; light linear switches (KS-33 Silver) may fire during search-drag because search pressure overlaps actuation pressure. Heavier tactile switches are the UX recommendation, against the typing preference from Umiko. Unresolved; mockup test planned.
- Prev/next: tap for track skip, hold for rewind/fast-forward under consideration, generous hold threshold, seek state shown on ring/toast.
- Win/Mac mode: prev/next keycodes and mic mute method differ per OS. Mode is a set-once setting in the on-device menu, never a blind key.
- Menu entry: dedicated small key, or long-press knob (open).

## Costing anchors (2026-12-09, estimates)

- XIAO RP2040 devkit route: about $45 cash for one unit without display. Integrated JLCPCB PCBA: about $76. Display adds about $27. LED ring not yet costed.
- Devkit route favored for a one-off; integrated only at volume or for form-factor reasons.

## Open forks

- Switch type and weight for blind search; cap profiles per row; homing features.
- Wired vs wireless.
- Mount method: screws, clamp, or tape. Desk edge clearance and knee clearance to measure.
- Encoder exact part, detent feel, knob height/material/knurl, vetted 24 mm source.
- Controller: XIAO RP2040 devkit vs integrated RP2040.
- Mic behavior: toggle vs push-to-talk vs push-to-mute.
- Case angle, section sculpting, display bezel, ring diffuser.
- Mockup test before PCB: printed faceplate, real switches, 30 blind trials per key, mic errors over 1 in 30 fails the layout.

## Ring behavior, decided 2026-12-09

16 LEDs kept. Dim idle, arc only while turning:
- Idle: ring off except one dim segment for mic state, amber live / red muted, about 5-10% brightness.
- Turning: volume arc at moderate amber, about 30%, fades after about 1 second.
- Speaker mute: short red segment, brief.
- Frosted diffuser ring over the LEDs so it reads as a soft arc, not dots.
- Firmware brightness cap mandatory for current budget.
