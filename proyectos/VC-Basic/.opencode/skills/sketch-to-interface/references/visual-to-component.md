# Visual Element → Component Mapping

This reference helps translate what you see in a sketch/photo into the correct VIBE-Controller
draw function. When multiple components could match, consider the context and ask the user.

## Rotary Controls

| Visual clue | Component | Function | Value type | `c` needs |
|-------------|-----------|----------|------------|-----------|
| Circle with arc/pie fill from ~7 o'clock clockwise | Knob | `drawKnob` | [0,1] | cx cy r name |
| Circle with tick marks or notch indicator | Dial | `drawDial` | [0,1] | cx cy r name |
| Circle with continuous rotation arrow / no end stops | Encoder | `drawEncoder` | free float | cx cy r name |
| Circle surrounded by a ring of dots (12-16 dots) | Rotary Encoder | `drawRotaryEncoder` | [0,1] | cx cy r name |
| Large circle with thick arc and percentage text | Macro Knob | `drawMacroKnob` | [0,1] | cx cy r name |

**How to distinguish in sketches:**
- Default to `drawKnob` for any circular control unless there's a clear visual hint otherwise
- Dots around the outside → `drawRotaryEncoder`
- Very large size + "%" or number inside → `drawMacroKnob`
- Labeled "ENC" or showing infinite rotation → `drawEncoder`

## Linear Controls

| Visual clue | Component | Function | Value type | `c` needs |
|-------------|-----------|----------|------------|-----------|
| Tall narrow rectangle, vertical thumb/handle | VFader | `drawVFader` | [0,1] | x y w h cx name |
| Wide short rectangle, horizontal fill/thumb | HFader | `drawHFader` | [0,1] | x y w h cx cy name |
| Square/rectangle with crosshair, two-axis | Pad | `drawPad` | {x,y} [0,1] | x y w h cx name |
| Circle inside a square region, two-axis | Joystick | `drawJoystick` | {x,y} [0,1] | x y w h cx name |
| Small box with up/down arrows or ▲▼ | NumericVal | `drawNumericVal` | [0,1] | cx cy w h name |

**Slider orientation rule:**
- Vertical = `drawVFader` + `sliderValFromY`
- Horizontal = `drawHFader` + `sliderValFromX`
- If the sketch shows both, you need both mapping functions

## Discrete Controls

| Visual clue | Component | Function | Value type | `c` needs |
|-------------|-----------|----------|------------|-----------|
| Small rectangle with text label, press-release | Button | `drawButton` | bool | x y w h cx cy name |
| Rectangle with on/off state (filled vs outline) | Toggle | `drawToggle` | bool | x y w h cx cy name |
| Pill shape with sliding circle | Switch | `drawSwitch` | bool | cx cy name |
| Row of dots below a label / step counter | StepBtn | `drawStepBtn` | int 0-7 | cx cy w h name |
| Square pad, often with shadow/glow | TrigPad | `drawTrigPad` | bool | cx cy w h name |

**Button vs Toggle:**
- If the sketch labels suggest one-shot actions (Play, Stop, Send, Fire) → Button (momentary)
- If the sketch labels suggest state (Mute, Solo, Enable, On/Off) → Toggle
- If unlabeled, grid of identical pads → could be either; default to Button unless grouped separately

## Display / Feedback Elements

| Visual clue | Component | Function | Value type | `c` needs |
|-------------|-----------|----------|------------|-----------|
| Text in a pill/rounded box | Label | `drawLabel` | string | cx cy w h name |
| Box showing a value with sub-label | ValueDisplay | `drawValueDisplay` | [0,1] | cx cy w h name |
| Box with monospace digits (000-999) | NumericDisplay | `drawNumericDisplay` | number | cx cy w h name |
| Small filled circle (status light) | LED | `drawLED` | bool | cx cy name |
| Arc of dots around something | LEDRing | `drawLEDRing` | [0,1] | cx cy r name |

## Meters

| Visual clue | Component | Function | Value | `c` needs |
|-------------|-----------|----------|-------|-----------|
| Horizontal/vertical bar with ticks | Meter | `drawMeter` | [0,1] | x y w h cx name |
| Segmented bar (green→amber→red) | LevelMeter | `drawLevelMeter` | [0,1] | x y w h cx name |
| Gradient bar with a peak hold line | PeakMeter | `drawPeakMeter` | val,peak [0,1] | x y w h cx name |

## Layout Architecture Decision

**Choose A-type (Grid) when:**
- Elements are arranged in a clear grid (same number per row)
- Rows contain the same type of element (row of knobs, row of sliders, row of buttons)
- The layout is uniform and repetitive
- The sketch looks like a mixer or channel strip array

**Choose B-type (Spatial/Zone) when:**
- Different sections of the interface have different layouts
- There are distinct zones (top area, center lane, side panels, bottom strip)
- Element sizes vary significantly between zones
- The sketch has a more creative/asymmetric arrangement
- There are mirrored left/right sections

**When in doubt:** If you see uniform rows → A-type. If you see independent sections → B-type.

## Common Sketch Patterns

### "Mixer" pattern → A-type
```
[K] [K] [K] [K] [K] [K]   ← row of knobs
[K] [K] [K] [K] [K] [K]   ← row of knobs
[S] [S] [S] [S] [S] [S]   ← row of sliders
[B] [B] [B] [B] [B] [B]   ← row of buttons
```
LAYOUT: NCOLS=6, K_ROWS=2, SL_ROWS=1, MOM_ROWS=1

### "Performance" pattern → B-type
```
[K][K][K]   [  S  ]   [K][K][K]    ← top: knobs + center slider
[K][K][K]   [  S  ]   [K][K][K]
   [B][B]   [  S  ]   [B][B]       ← bottom: button blocks + sliders
   [B][B]              [B][B]
      [k][k][k]  [k][k][k]         ← small bottom knobs
```
LAYOUT: TOP_ROWS=2, TOP_COLS_PER_SIDE=3, CENTER_VSLIDER_COUNT=3, etc.

### "DJ" pattern → B-type
```
[===HFader===]                      ← crossfader
[K] [K]    [Pad]    [K] [K]        ← knobs + XY pad
[S] [S]    [Pad]    [S] [S]        ← sliders + pad
[B] [B] [B] [B] [B] [B] [B] [B]   ← button row
```

### "Synth" pattern → A-type or B-type depending on uniformity
```
[MacroK] [MacroK] [MacroK] [MacroK]   ← macro knobs
[K] [K] [K] [K] [K] [K] [K] [K]       ← parameter knobs
[S] [S] [S] [S]                         ← sliders (envelope?)
[T] [T] [T] [T] [T] [T] [T] [T]       ← toggles
```
