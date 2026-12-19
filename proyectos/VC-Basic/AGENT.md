# CLAUDE.md — VIBE-Controller Basic

## Project

Lightweight HTML Canvas UI component library for TouchDesigner.
Edit HTML files and reload in TouchDesigner. No build system.

Directory layout:

- `UI/` — interface HTML files (the actual UIs loaded by TouchDesigner)

Key files:

- `UI/VC-basic.html` — default working interface; use it as the starting example when creating a new interface

**Your objective is to create `UI/VC-basic-xxx.html` type files**

**With xxx replaced by the name of the new theme**

---

## Code Structure

Every interface file has two clearly separated sections:

- **Immutable** — TD communication protocol (`_tdPush` input, POST to port 9980 output), `Output` module, pointer handlers, `runDraw()`. Do not touch.
- **Editable** — layout constants, label arrays, color families, control counts, draw calls.

Key architectural pieces:

- `getLayout(W, H)` — pure function returning pixel rects/circles for all controls; called every frame
- `Output.setAll({...})` + `Output._flush()` — called at end of each frame to send values to TD
- `pointerDown/Move/Up` — unified handler for both DOM mouse and TD pointer input
- `KNOB_SENS = 150` — pixels of drag for full [0,1] sweep
- `sliderValFromY(py, sl)` — maps pointer Y to VFader value (must match draw geometry)
- `sliderValFromX(px, sl)` — maps pointer X to HFader value when an HFader is used

---

## Layout Constants

Layout is controlled by simple `const` variables the user edits directly in the HTML file. For example:

```js
const NCOLS    = 8;   // 0..16: controls per row
const K_ROWS   = 3;   // 0..6 : knob rows
const SL_ROWS  = 1;   // 0..6 : slider rows
const MOM_ROWS = 1;   // 0..6 : momentary rows
const TOG_ROWS = 1;   // 0..6 : toggle rows
```

`getLayoutConfig()` reads these constants directly and computes element counts + dynamic labels.

To change layout, edit the constants and reload.

### `getLayoutConfig()` → counts + labels

```js
function getLayoutConfig() {
  const knobCount   = K_ROWS * NCOLS;
  const sliderCount = SL_ROWS * NCOLS;
  const momCount    = MOM_ROWS * NCOLS;
  const toggleCount = TOG_ROWS * NCOLS;
  return {
    nCols: NCOLS, kRows: K_ROWS, slRows: SL_ROWS, momRows: MOM_ROWS, togRows: TOG_ROWS,
    knobCount, sliderCount, momCount, toggleCount,
    knobLabels:   Array.from({ length: knobCount },   (_, i) => `K${i + 1}`),
    sliderLabels: Array.from({ length: sliderCount }, (_, i) => `S${i + 1}`),
    momLabels:    Array.from({ length: momCount },    (_, i) => `M${i + 1}`),
    togLabels:    Array.from({ length: toggleCount }, (_, i) => `T${i + 1}`)
  };
}
```

Labels are **always dynamic** — never use fixed static arrays. Label names = output channel names.

### `syncStateForLayout(cfg)`: resize state arrays

Resizes state arrays to match the current counts and resets `activeEl` if its index is now out of range.

---

## Layout Design Rules

Safety rules:

- Keep explicit left and right margins when column count grows.
- Compute columns from side padding and cap button widths with an edge margin.
- Do not allow first/last columns to touch canvas borders.

Slider rules:

- `drawVFader()` geometry and `sliderValFromY()` must share the same paddings/track math.
- If you change slider paddings in drawing code, update pointer mapping in the same change.
- If the layout uses HFaders, `drawHFader()` geometry and `sliderValFromX()` must also stay synchronized.
- For dense layouts, allow adaptive vertical extension of slider area while keeping row spacing readable.

---

## TD ↔ Interface Protocol

**Interface → TD:** `Output` module POSTs JSON to `http://localhost:9980/output` on every frame where values changed (string-comparison deduplication).

**Output channel names = label names.** Knobs, sliders, momentary and toggle arrays send their values under keys that match the item label exactly (e.g. label `K1` → output key `K1`).

Canvas background is `rgba(0,0,0,0)` — composites transparently over TD's render output.

| Reserved TD input channel | Purpose                             |
| ------------------------- | ----------------------------------- |
| `td_resX`, `td_resY`      | Canvas resize (default 1280 × 720)  |
| `td_u`, `td_v`            | TD pointer position (normalized UV) |
| `td_lselect`              | TD pointer press (>= 0.5 = down)    |

---

## Component Quick-Reference

> The table below lists existing components for reference. It is **not a constraint** — new components can be created freely using the same Canvas 2D API and color family conventions.

Most interactive draw functions use signature `(ctx, c, val, fam, active)`.
`fam` = `ROSE` | `AMBER` | `TEAL` — color family object (`fill`, `track`, `dim`, `text`, `btn_off`, `btn_txt`).
`active` = boolean (true while pointer is held on this control; omitted on some display/meter helpers).
Special cases: `drawPeakMeter(ctx, c, val, peak, fam)` and `drawLabel(ctx, c, text, fam)`.

```js
const ROSE  = { fill:'#e88da3', track:'#f5d0d9', dim:'#fbedf0', text:'#8a3048', btn_off:'#f5d0d9', btn_txt:'#b0506a' };
const AMBER = { fill:'#e8a94e', track:'#f5dfba', dim:'#fdf3e4', text:'#7a5520', btn_off:'#f5dfba', btn_txt:'#9a7030' };
const TEAL  = { fill:'#5cc5a8', track:'#beead9', dim:'#e6f7f0', text:'#2a6e55', btn_off:'#beead9', btn_txt:'#3a8868' };
const ARC_START = 3 * Math.PI / 4;
const ARC_RANGE = 3 * Math.PI / 2;
```

| Function             | `c` must have      | `val` type      | Notes                                      |
| -------------------- | ------------------ | --------------- | ------------------------------------------ |
| `drawKnob`           | cx cy r name       | [0,1]           | primary knob style (theme-defined)         |
| `drawDial`           | cx cy r name       | [0,1]           | alternate dial style (may alias knob)      |
| `drawEncoder`        | cx cy r name       | free float      | wraps full rotation, no clamp              |
| `drawRotaryEncoder`  | cx cy r name       | [0,1]           | outer LED ring (16 dots)                   |
| `drawMacroKnob`      | cx cy r name       | [0,1]           | thick arc + % text                         |
| `drawVFader`         | x y w h cx name    | [0,1]           | use `sliderValFromY(py,sl)` for click      |
| `drawHFader`         | x y w h cx cy name | [0,1]           | horizontal fill + thumb (`sliderValFromX`) |
| `drawJoystick`       | x y w h cx name    | {x,y} [0,1]     | circular gate, stick dot                   |
| `drawPad`            | x y w h cx name    | {x,y} [0,1]     | rect gate, dashed crosshair                |
| `drawNumericVal`     | cx cy w h name     | [0,1]           | triangle drag box                          |
| `drawButton`         | x y w h cx cy name | bool            | momentary, label = c.name                  |
| `drawToggle`         | x y w h cx cy name | bool            | toggle visual style is theme-defined       |
| `drawSwitch`         | cx cy name         | bool            | pill with sliding thumb                    |
| `drawStepBtn`        | cx cy w h name     | int 0-7         | dot progress row                           |
| `drawTrigPad`        | cx cy w h name     | bool            | square pad + shadow glow                   |
| `drawLabel`          | cx cy w h name     | string          | static pill box                            |
| `drawValueDisplay`   | cx cy w h name     | [0,1]           | white box, "VALUE" sub-label               |
| `drawNumericDisplay` | cx cy w h name     | number          | 3-digit zero-padded monospace              |
| `drawLED`            | cx cy name         | bool            | circle + glow                              |
| `drawLEDRing`        | cx cy r name       | [0,1]           | 12-dot arc ring                            |
| `drawMeter`          | x y w h cx name    | [0,1]           | bar + tick marks                           |
| `drawLevelMeter`     | x y w h cx name    | [0,1]           | 10 segments green to amber to rose         |
| `drawPeakMeter`      | x y w h cx name    | val, peak [0,1] | gradient fill + peak hold line             |
