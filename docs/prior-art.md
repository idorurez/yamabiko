# Prior art check, 2026-12-09

Question: does Yamabiko already exist? It feels obvious. Answer: every piece exists, the combination does not appear to.

## Closest relatives

- **Pikatea Macropad** (GB2/GB3/FK1): the under-desk ancestor. Angled plate, screws or mounting tape to the underside of desk or monitor, knob for volume, press for mute, buttons for play/pause/next/previous, QMK/Vial. No display, no LED ring, no dedicated mic key. Store closed December 2024.
  - https://docs.pikatea.com/PikateaMacropadGB3/
- **SayoDevice O3C** and similar AliExpress pads: 3 keys, large knob, small color screen, desktop, proprietary software. Screen plus knob exists commercially, under-desk and QMK do not come with it.
- **DIY OLED macropads**: countless GitHub/Instructables builds with 128x32 OLED, EC11 encoder, a few keys, RGB. Desktop pucks, tiny OLED, layer legends. None found with a DOGM128 amber LCD.
- **QMK ST7565 driver**: exists, primary consumer is the Ergodox Infinity 128x32 module. A 128x64 DOGM128 in a macropad is not a known build.
  - https://docs.qmk.fm/features/st7565

## What appears to be new here

The intersection: under-desk angled mount + 24 mm knob with LED ring + DOGM128 amber LCD for menu/toasts + 2u corner mic key + simple-controls-only mapping + printed sculpted case. Each constraint is common; together they are niche, which is why it feels obvious and still does not exist as a product or a known open design.

Confidence: medium-high that no exact equivalent is commercially available or published as open hardware, based on niche-store, AliExpress, and web searches on 2026-12-09. Absence cannot be proven; a private or obscure build could exist.
