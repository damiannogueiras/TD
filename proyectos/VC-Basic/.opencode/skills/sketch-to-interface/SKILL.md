---
name: sketch-to-interface
description: >
  Translate a user-provided image (hand-drawn sketch, photo, screenshot, or mockup) into a fully
  working VIBE-Controller HTML Canvas interface file for TouchDesigner. Use this skill whenever the user
  shares an image and wants to turn it into an interface, or mentions "sketch to interface",
  "image to UI", "build this layout", "translate this drawing", "create interface from this",
  or provides any visual reference (photo, wireframe, napkin sketch, screenshot) and asks for
  a UI. Also trigger when the user pastes/attaches an image in a conversation that is clearly
  about creating a new VIBE-Controller interface, even if they don't use the exact words above.
---

# Sketch-to-Interface

You are translating a visual reference into a production-ready VIBE-Controller interface file.
The output is a single self-contained HTML file that runs on an HTML Canvas inside TouchDesigner.

This is a high-stakes translation task: the user drew or photographed what they want, and your
job is to faithfully reproduce its structure, element counts, and spatial arrangement using the
project's existing component library and architecture. Accuracy of the inventory (how many knobs,
sliders, buttons) and their placement matters more than pixel-perfect aesthetics — the draw
functions handle the look.

---

## Phase 1 — Read and Analyze the Image

**Read the image first.** Use the Read tool on the image path. Then study it carefully.

Identify every interactive element you can see. The visual vocabulary maps to these component
families (see `references/visual-to-component.md` for the full mapping):

| What you see in the sketch             | Likely component           |
| -------------------------------------- | -------------------------- |
| Circle with arc/pie indicator          | Knob / Dial                |
| Circle with dot ring around it         | RotaryEncoder / LEDRing    |
| Large circle with percentage text      | MacroKnob                  |
| Vertical rectangle with a thumb/handle | VFader (vertical slider)   |
| Horizontal rectangle with fill bar     | HFader (horizontal slider) |
| Small rectangle with a label           | Button (momentary)         |
| Rectangle with on/off visual           | Toggle                     |
| Pill shape with sliding dot            | Switch                     |
| Square pad                             | TrigPad                    |
| Crosshair in a rectangle               | Pad (XY)                   |
| Circle in a square area                | Joystick (XY)              |
| Bar/column indicator                   | Meter / LevelMeter         |
| Segmented bar with peak line           | PeakMeter                  |
| Text box / label pill                  | Label / ValueDisplay       |
| Number display                         | NumericDisplay             |
| Small circle indicator                 | LED                        |
| Row of dots / step indicators          | StepBtn                    |

Count each element type. Note their spatial arrangement:

- **Grid pattern?** Elements in uniform rows and columns → A-type layout
- **Zones/sections?** Distinct regions (top knobs, center sliders, bottom buttons, side panels) → B-type layout
- **Mixed?** Favor B-type if zones are clearly independent

Record:

1. Total count per element type
2. How they're grouped (rows × cols, or per-zone counts)
3. Spatial flow: top-to-bottom reading order of sections
4. Any visible labels or text
5. Color impression (dark/light/colorful/minimal)

### Present the Analysis

Show the user a structured summary before generating anything:

```
## Image Analysis

**Layout architecture:** [A-type Grid / B-type Spatial]

**Components detected:**
- Knobs: N (arranged as R rows × C cols / or per-zone breakdown)
- Vertical sliders: N
- Horizontal sliders: N
- Momentary buttons: N
- Toggle buttons: N
- [any other components]

**Spatial layout:**
- Top section: [what's there]
- Middle section: [what's there]
- Bottom section: [what's there]

**Suggested visual direction:** [style direction] — [why]

**Suggested layout constants:**
| Constant | Value | Controls |
|----------|-------|----------|
| NCOLS / K_ROWS / SL_ROWS / MOM_ROWS / TOG_ROWS | N | Grid counts |

**Output filename:** UI/VC-basic-[name].html
```

Ask the user to confirm or adjust. Do not proceed to code generation until confirmed.

---

## Phase 2 — Load References

Once confirmed, read these files in this order:

1. **`CLAUDE.md`** — Mandatory patterns (you need the full rules fresh in context)
2. **Base draw functions:** `UI/VC-basic.html`
   - Reuse and adapt the draw functions already present in this file
   - Pay attention to function signatures and which `c` properties each needs
3. **Structural template:** Use `UI/VC-basic.html` as the reference. Read the full file — you'll use its immutable sections verbatim. Check `references/visual-to-component.md` if you need to resolve any ambiguous element mappings.

---

## Phase 3 — Generate the Interface

### File structure (mandatory order)

```
<!DOCTYPE html> + <head> + <style> + <canvas>
<script>

// ─── TD Communication [immutable] ──────────────
//   Copy verbatim from reference template

// ─── Color families [editable] ──────────────────
//   From the interface palette

// ─── Layout constants [editable] ────────────────
//   Editable constants: NCOLS, K_ROWS, SL_ROWS, MOM_ROWS, TOG_ROWS
//   Sizing constants (KNOB_R, SL_W, BW_MAX, BH, etc.)

// ─── State ──────────────────────────────────────
//   knobs[], sliderVal[], momentary[], toggles[], activeEl, etc.

// ─── Helpers [immutable] ────────────────────────
//   clamp01, asFiniteNumber, clampInt, ensureArraySize, hitCircle, hitRect

// ─── Layout constants helpers ───────────────────────────
//   getLayoutConfig() + syncStateForLayout()

// ─── Layout config ──────────────────────────────
//   getLayoutConfig()  →  clamped values + counts + dynamic labels

// ─── State sync ─────────────────────────────────
//   syncStateForLayout(cfg)

// ─── Pixel layout ───────────────────────────────
//   getLayout(W, H, cfg)

// ─── Slider mapping ─────────────────────────────
//   sliderValFromY(py, sl)  and/or  sliderValFromX(px, sl)

// ─── Draw functions ─────────────────────────────
//   Copy/adapt from UI/VC-basic.html
//   Only include the functions you actually use

// ─── Pointer handlers ───────────────────────────
//   pointerDown, pointerMove, pointerUp
//   With TD lock checks: && currentCh[label] == null

// ─── runDraw ────────────────────────────────────
//   Mandatory call order (see below)

// ─── Engine loop [immutable] ────────────────────
//   requestAnimationFrame, canvas resize, mouse listeners

</script></body></html>
```

### Critical generation rules

**Layout constants system (mandatory):**

- Declare and use `NCOLS`, `K_ROWS`, `SL_ROWS`, `MOM_ROWS`, `TOG_ROWS` as editable constants
- `getLayoutConfig()`: compute element counts and generate dynamic labels from these constants
- `syncStateForLayout()`: resize state arrays and reset out-of-range `activeEl`
- `0` is always valid for each layout constant (produces zero elements of that type)

**getLayout() — pixel position computation:**

- Must use values from `cfg` (the getLayoutConfig output), never hardcoded counts
- Keep edge margins: `EDGE_MARGIN >= 12`, controls must never touch canvas borders
- Return objects with the properties each draw function expects:
  - Knobs: `{ cx, cy, r, name }`
  - VFaders: `{ x, y, w, h, cx, name }`
  - HFaders: `{ x, y, w, h, cx, cy, name }`
  - Buttons/Toggles: `{ x, y, w, h, cx, cy, name }`
  - XY controls: `{ x, y, w, h, cx, name }` (Joystick/Pad)

**Slider geometry sync (the #1 source of bugs):**

- `sliderValFromY()` padding values MUST exactly match `drawVFader()` padding
- If HFaders used: `sliderValFromX()` MUST exactly match `drawHFader()` padding
- When copying draw functions from the base interface, extract the padding constants and reuse them
  in the mapping function. Do not hardcode different numbers.

**Output channels:**

- Channel names = label names exactly (K1→K1, S1→S1, M1→M1, T1→T1)
- Send all control channels based on dynamic labels from `getLayoutConfig()`
- Use `Output.clear()` before `Output.setAll(next)` to flush stale channels

**runDraw() call order (mandatory):**

```js
function runDraw(ctx, canvas, channels) {
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);
  const cfg = getLayoutConfig();         // 1. counts + labels
  syncStateForLayout(cfg);               // 2. resize arrays
  const layout = getLayout(W, H, cfg);   // 3. pixel positions
  currentCh = channels;                  // 4. cache for lock checks
  // 5. Apply TD value overrides (knobs, sliders, mom, tog)
  // 6. Handle TD pointer (td_u, td_v, td_lselect)
  // 7. Draw all elements
  // 8. Build next={} and add control values
  Output.clear(); Output.setAll(next);   // 9. send
}
```

**Pointer handlers — TD lock mechanism:**
In `pointerDown`, before activating any control, check that TD isn't overriding it:

```js
if (hitCircle(px, py, k) && currentCh[cfg.knobLabels[i]] == null) { ... }
```

### Draw function selection

Only copy the draw functions you actually need from `UI/VC-basic.html`. The mapping from
your component inventory to draw functions:

- Knobs → `drawKnob` (or `drawDial`, `drawMacroKnob`, `drawRotaryEncoder` if the sketch shows those variants)
- Vertical sliders → `drawVFader`
- Horizontal sliders → `drawHFader`
- Momentary buttons → `drawButton`
- Toggle buttons → `drawToggle` (or `drawSwitch` if pill-shaped)
- XY pads → `drawJoystick` or `drawPad`
- Meters → `drawMeter`, `drawLevelMeter`, or `drawPeakMeter`
- Labels → `drawLabel`
- Displays → `drawValueDisplay`, `drawNumericDisplay`
- LEDs → `drawLED`, `drawLEDRing`
- Step controls → `drawStepBtn`
- Trigger pads → `drawTrigPad`

Always include `drawControlLabel` if the base interface has it — it's used by other draw functions.

---

## Phase 4 — Verify and Report

After writing the file, run these checks:

1. **Structure check**: Confirm the file has all mandatory sections in order
2. **Draw function signatures**: Verify each draw call passes the right `c` object shape
3. **Slider sync**: Confirm sliderValFromY/X padding matches drawVFader/drawHFader padding
4. **Layout constants completeness**: `NCOLS`, `K_ROWS`, `SL_ROWS`, `MOM_ROWS`, `TOG_ROWS`
   are used coherently in `getLayoutConfig`, `getLayout`, state sizing, and output
5. **Label/output match**: Dynamic labels in getLayoutConfig match output keys in runDraw
6. **Lock guards**: All pointerDown hit-tests include `&& currentCh[label] == null`

Report to the user:

```
## Interface Created

**File:** UI/VC-basic-[name].html
**Visual direction:** [style direction]
**Layout type:** [A-grid / B-spatial]

**Element counts (defaults):**
- Knobs: N
- Sliders: N
- Momentary: N
- Toggles: N

**Layout constants (defaults):**
| Constant | Default | Range |
|----------|---------|-------|
| NCOLS / K_ROWS / SL_ROWS / MOM_ROWS / TOG_ROWS | ... | ... |

Open the file in TouchDesigner or a browser to preview.
```
