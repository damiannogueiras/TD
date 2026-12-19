# VIBE-Controller for TouchDesigner: New Interface Engine for the Age of AI

*Design complex TD interfaces in minutes not hours. Just describe, sketch, or drop a reference.*

---

## The Problem

We all need UI! Building interfaces in TouchDesigner has never been a pleasure. While TD can technically produce all kinds of UIs, the process could be tedious, the design workflow is sometimes limited, and achieving a polished, high-quality visual result is difficult with the built-in tools.

## The Solution

**VIBE-Controller** changes that completely: describe or draw the UI you want and get it fully functional and wired inside TouchDesigner. By combining a lightweight HTML Canvas engine with Claude Code (or other Agentic Coding platform), you can create and customize control interfaces far more easily, designing the layout exactly the way you want.

---

## What It Is

VIBE-Controller for TouchDesigner is a small, elegant engine that lets a single-file HTML Canvas UI run inside TouchDesigner. It provides:

- **A fully interactive control interface** rendered directly inside TouchDesigner, controllable in a Panel COMP
- **Automatic data streaming**: all control values are streamed to TD via a Web Server and instantly available as channels in a CHOP
- **An editable codebase**: modify the interface HTML file to change the look, feel, and layout of your interface
- **Bidirectional engine [Pro]**: TouchDesigner can push data back to the interface for display, and override any control value in real time
- **Load/Save presets [Pro]**: snapshot and recall the state of any parameter across 16 presets (automatically saved in DATs on the TD side). Presets can be controlled from TD or from the interface itself
- **Auto Layout [Pro]**: the AI exposes layout variables that TD can adjust at runtime to reconfigure the interface without editing HTML
- **Multiple themes [Pro]**: ready-to-use, polished bidirectional UI templates you can drop in directly or use as a starting point for new designs

### Claude Code Integration (where it gets interesting...)

Claude Code lets you go further. Instead of editing code manually, simply **describe in natural language how you want the interface to change**. Claude will write the code to modify the interface HTML accordingly. A simple reload in TouchDesigner is all it takes to see the result, fully interactive. A dedicated `CLAUDE.md` file gives the AI all the direction it needs to modify or create interfaces correctly.

### Sketch-to-Interface Skill

Inside Claude Code, a companion skill (`/sketch-to-interface`) lets you go even further: **upload a photo or a hand-drawn sketch** of an interface idea and Claude Code will convert it into a working HTML Canvas interface. From a napkin drawing to a functional TD controller, no coding required. You can also give Claude **design references** (screenshots, mood boards, color palettes) to guide the visual style.

---

## Packages Available

### VIBE-Controller Basic (Free Download)

**Use, modify, and build real TouchDesigner UI controllers without wiring a single node.**

- Unidirectional engine (UI → TD)
- 100% editable HTML Canvas UI
- Fully interactive inside a Panel COMP
- 1 ready-to-use theme (100% editable)
- Claude Code ready with `CLAUDE.md`
- Claude Code skill included: `/sketch-to-interface`



### VIBE-Controller Pro (Patreon subscription)

**Everything in Basic, plus the tools to go further.**

- **Bidirectional engine (UI ↔ TD)**
- **4 polished themes × 5 layouts = 20 ready-to-use/modify controllers**
- **Preset system: store and recall full UI states from TD**
- **Auto Layout: reconfigure control counts from TD without editing HTML**
- 100% editable HTML Canvas UI
- Fully interactive inside a Panel COMP
- Claude Code ready with `CLAUDE.md`
- Claude Code skill included: `/sketch-to-interface`



### How to Choose

Basic does everything: any interface, any layout, built from a description or a sketch.

Choose the Pro package to **go faster**: save time and tokens with ready-made templates and auto layout combinations, and **go further** with the fully bidirectional engine for binding input data, and a preset system to save and recall parameter states — a must-have for live installations and performances.

---

# Getting Started with Basic

### Use it in TouchDesigner

#### Engine: VIBE_CONTROLLER_BASIC.tox

This is the TouchDesigner component. It loads your interface into TouchDesigner and lets you interact with it directly using the mouse or a touchscreen by opening the component in **View mode**.

The component has 3 parameters:

- **UI HTML Source**: path to your HTML interface file in the `UI/` folder
- **Reload**: button to reload the page
- **UI Frame rate**: The UI refresh rate is fixed, not auto-adaptive. If your project runs below 60 fps, you can lower the refresh rate; half your actual fps is a good starting point.

Note: the component's resolution is used to set the canvas resolution of the interface.

**Outputs:**

- **TOP**: the rendered interface as a texture (The canvas can be transparent based on your needs)
- **CHOP**: all normalized parameter values sent by the interface

#### UI web interface: UI/VC-basic.html

This is the interface file loaded by the TouchDesigner component. This is the file you edit to change the layout or design of your interface.

The Basic layout follows a classic MIDI controller layout (Novation, Akai, etc.), organized top to bottom:

- Rows of knobs
- Rows of faders
- Rows of buttons (momentary and/or toggle)

In the Basic package, you can configure the number of elements directly in the HTML file:

```js
// --- Layout constants [editable] ---
const NCOLS    = 8;   // number of columns
const K_ROWS   = 3;   // rows of knobs
const SL_ROWS  = 1;   // rows of sliders
const MOM_ROWS = 1;   // rows of momentary buttons
const TOG_ROWS = 1;   // rows of toggle buttons
```

Beyond adjusting these constants, the file can be edited manually or with AI assistance to match your exact needs.

#### Other files

- `CLAUDE.md` (for AI): instruction file for editing the interface with Claude Code
- `README.md`: this documentation

## Project Structure for BASIC

```
VIBE-Controller-BASIC/
  CLAUDE.md                          # AI instructions for interface creation
  README.md                          # This file
  VIBE_CONTROLLER_BASIC.tox           # TouchDesigner TOX
  UI/
    VC-basic.html            # Default basic interface
```

---

# Getting Started with Pro

The Pro package includes a more complete TouchDesigner component as well as a folder of ready-to-use interfaces with varied designs.

Note: the Pro engine (`VIBE_CONTROLLER_PRO.tox`) is different from the Basic engine (`VIBE_CONTROLLER_BASIC.tox`). The Pro interfaces (`UI/VC-pro-xxx.html`) are also different from the Basic interface (`UI/VC-basic.html`), as are the themes and the `CLAUDE.md` file. Do not mix them.

### Engine: VIBE_CONTROLLER_PRO.tox

This is the complete version of the VIBE-Controller engine, with additional features on top of the Basic engine. See the Basic engine description for parameter details.

#### Input Stream

The Pro engine has a CHOP input that lets you send data from TouchDesigner to the interface. You can send parameter values from TD to the interface to display them or to override controls. The expected input channel names match the output channel names. The rule is simple: if TouchDesigner sends a value for a given channel, the interface overrides that control (it becomes read-only); if no value is sent, the user retains full interactive control.

#### Layout

The Layout module gives you direct access from TouchDesigner to layout variations proposed by the AI. When creating an interface, the AI automatically exposes a set of UI configuration parameters that it deems relevant (e.g., number of rows, columns, knob counts). You can also ask the AI to expose additional parameters if needed.

The layout must be initialized: when loading an interface, use the "Init Layout" pulse to update the layout parameters.

Note: once you have settled on a layout, you can deactivate the Layout component if you wish. While it uses minimal resources, it is no longer needed during regular use.

#### Preset

The Pro version includes a preset module that lets you save and recall the positions of your interface parameters. Presets are stored on the TouchDesigner side in DAT tables, so you can inspect and edit the saved values if needed.

Usage is simple. There are three modes (accessible from TouchDesigner or from the interface):

- **S (Save)**: click a preset slot to save the current parameter state
- **D (Delete)**: click a preset slot to clear its stored values
- **L (Load)**: default mode. Click a preset slot to recall saved parameter values

In the Preset module you also have access to a **Transition Time** parameter, which sets the interpolation duration when loading a preset.

Important: the preset module saves the CHOP parameters that enter and outputs the ones that are stored. The rule on Load is straightforward: it injects the parameters that are present in the interface. Note: when you change the layout, the stored values may no longer match. It is recommended to clear your preset slots when doing so. To put it simply: one layout = one preset.

### UI controller interface: UI/VC-pro-xxx.html

The Pro interface files are richer than the Basic version. They support bidirectional data streams, dynamic layout variations controlled from TD, and the preset system. They can also include a preset bar (which can be shown or hidden).



### Controller Themes

The Pro package ships with 4 themes:

- `controller-theme-classic` (default warm palette)
- `controller-theme-bright` (light, vibrant colors)
- `controller-theme-joyful` (colorful, playful style)
- `controller-theme-minimal` (clean, reduced aesthetic)

Each theme is provided as a `.md` file (draw-function source code for AI) and a `.html` file: interactive visual reference showing all available components for a given theme (not a limitation, be creative!).

#### Other files

- `CLAUDE.md` (for AI): instruction file for editing the interface with Claude Code (specific for Pro version)
- `README.md`: this documentation

---

## Project Structure for PRO

```
VIBE-Controller-PRO/
  CLAUDE.md                          # AI instructions for interface creation
  README.md                          # This file
  VIBE_CONTROLLER_PRO.tox           # TouchDesigner TOX
  UI/
    VC-pro-classic-[A–E].html  # Classic theme, 5 layouts
    VC-pro-bright-[A–E].html   # Bright theme, 5 layouts
    VC-pro-joyful-[A–E].html   # Joyful theme, 5 layouts
    VC-pro-minimal-[A–E].html  # Minimal theme, 5 layouts
  Themes/
    controller-theme-classic.md       # Classic theme draw functions (AI source)
    controller-theme-classic.html     # Classic theme visual reference
    controller-theme-bright.md
    controller-theme-bright.html
    controller-theme-joyful.md
    controller-theme-joyful.html
    controller-theme-minimal.md
    controller-theme-minimal.html
```

---

# USING AI TO CREATE UI

This section is relevant for both Basic and Pro if you want to modify or create new interface files with AI.

You can create additional interface files in the `UI/` directory. Always keep the original interface file as a reference. Editing can be done manually, but it is far more interesting to use an agentic coding system to make modifications.

The system is built with Claude Code conventions, but you can also use other agentic tools (Cursor, Windsurf, Codex, etc.) to make modifications.

### Open in Claude Code

Steps for Claude Code:

Launch Claude Code in the project directory:

```bash
cd path/to/VIBE-Controller
claude
```

Claude Code will automatically read `CLAUDE.md` and understand the project structure, constraints, and editable areas. This file is intended for the AI, but feel free to read it yourself if you want to understand the technical logic of the project. If you are using another agentic environment, prompt it to read `CLAUDE.md` to load the full project context.

### Modify the Interface with an Agentic Coding Tool

Describe what you want:

> *"Create a new interface file my-interface.html inspired by controller-theme-classic.html where you replace the knobs with large dials and add a label area above each one"*

Here is some vocabulary to help you describe your interface:

**Control Elements**

- **Rotary controls**: Knob, Dial, Timer, Encoder, Macro Knob...
- **Linear controls**: Slider, Vertical Fader, Horizontal Fader, Joystick, XY Pad, Numerical Value...
- **Discrete controls**: Button, Momentary Button, Toggle Button, Switch, Step Button, Trigger...

**Display Elements** Label, Value Display, Numeric Display, LED Indicator, LED Ring, Meter, VU Meter, Level Meter, Peak Meter

**Layout Elements** Row, Column, Grid, Panel, Section, Container, Group, Control Strip, Control Block

**Positioning** Top, Bottom, Left, Right, Center, Top Left Corner, Top Right Corner, Bottom Left Corner, Bottom Right Corner

**Style / Visual Design** Color Theme, Dark Theme, Light Theme, Gradient, Depth, Shadow, Glow, Outline, Rounded Corners, Flat Design, Spacing, Margin, Padding

**Layout Actions** Add, Remove, Replace, Move, Arrange, Resize, Align, Distribute, Group, Duplicate

This list is not exhaustive. It is provided purely as an example. Your imagination (and the LLM's understanding) is the limit.

### Create a UI from a sketch

One very convenient way to create an interface is not to prompt it, but to draw it. Grab a pen and paper, sketch out your dream interface, take a photo of it, and hand the image to Claude Code.

You don't need to be precise, a rough layout with labeled zones is enough. Indicate the type of controls you want (knobs, faders, buttons), their rough grouping, and any labels. Claude Code will interpret the sketch, map it to the available components, and produce a fully working interface.

You can also combine a sketch with a design reference: use the sketch for layout and an existing theme file for the visual style.

Example prompt:

> "Create a new interface file named my-sketch.html, using the attached image as the layout and controller-theme-classic.html as the design reference."



To guide the style further, you can add:

> "Keep the color palette close to the reference but make the knobs larger and add value labels below each one."



The `/sketch-to-interface` skill inside Claude Code is purpose-built for this workflow; it often helps produce better results. It loads all the necessary context automatically so you don't have to set anything up.



---

### Tips and Notes

- It is worth noting that, although it is easier and often more satisfying to create interfaces using VIBE-Controller, native TouchDesigner interfaces remain faster in execution.
- Be careful when loading HTML files in WebRender: an incorrect file can cause TouchDesigner to crash.
- If you modify your network while manipulating presets, you may experience jumps during transitions. Use Perform mode for the best results.
- If you see a warning on your WebRender, it is non-blocking. Simply reload the page to dismiss it.
- For the code part, this is mainly an AI-based project — if you have a problem, just ask AI!

---

## AUTHOR

→ [www.patreon.com/infratonal](http://www.patreon.com/infratonal)  
→ [www.instagram.com/infratonal_av](http://www.instagram.com/infratonal_av)  
→ [www.infratonal.com](http://www.infratonal.com)



---



## License

MIT
