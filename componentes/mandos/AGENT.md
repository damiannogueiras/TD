# AGENT.md — VIBE-Controller Basic (adaptación local)

## Proyecto

Biblioteca ligera de interfaces HTML Canvas para TouchDesigner.
Se editan los archivos HTML y se recarga en TouchDesigner; no hay sistema de build.
Los comentarios y la documentación nueva del repo son en **español** (ver `AGENTS.md` en la raíz).

Estructura:

- `UI/` — archivos HTML cargados por `webrender1` dentro de `componentes/principal.toe`

Archivos reales:

- `UI/mando_base.html` — **plantilla base, no editar**: copia limpia del diseño estándar con comentarios en español y bloque de comunicación con `Output` robusto (anti-backoff). Es el punto de partida para cualquier interfaz nueva.
- `UI/mando_danza.html` — interfaz activa cargada en `principal.toe`; se puede modificar libremente sin afectar a la base.
- `UI/mando_rufina.html` — variante con el mismo bloque de comunicación robusto (etiqueta de error `[mando_rufina]`); conserva su distribución propia de 16 columnas.

**Objetivo al crear una interfaz nueva:** copiar `UI/mando_base.html` a `UI/mando-<nombre>.html`, cambiar la etiqueta del `console.error` y conservar intacto su bloque de comunicación con TD.

---

## Code Structure

Every interface file has two clearly separated sections:

- **Inmutable** — protocolo de comunicación con TD (`_tdPush` de entrada, POST al puerto 9980), módulo `Output`, manejadores de puntero y `runDraw()`. **No tocar salvo para copiar el bloque actualizado de `UI/mando_base.html`**.
- **Editable** — constantes de distribución, etiquetas, familias de color, cantidad de controles y llamadas de dibujo.

Piezas clave:

- `getLayout(W, H)` — función pura que devuelve rectángulos/círculos en píxeles para todos los controles; se llama en cada frame
- `Output.setAll({...})` + `Output._flush()` — se llama al final de cada frame para enviar valores a TD; **deduplica por cadena, coalesce envíos en vuelo (`_inFlight`) y aplica backoff exponencial ante fallos** (ver sección local más abajo)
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

**Interfaz → TD:** el módulo `Output` hace POST de JSON a `http://localhost:9980/output` solo cuando los valores cambian (deduplicación por comparación de cadena), con un único `fetch` en vuelo y reintento con backoff.

**Output channel names = label names.** Knobs, sliders, momentary and toggle arrays send their values under keys that match the item label exactly (e.g. label `K1` → output key `K1`).

Canvas background is `rgba(0,0,0,0)` — composites transparently over TD's render output.

| Reserved TD input channel | Purpose                             |
| ------------------------- | ----------------------------------- |
| `td_resX`, `td_resY`      | Canvas resize (default 1280 × 720)  |
| `td_u`, `td_v`            | TD pointer position (normalized UV) |
| `td_lselect`              | TD pointer press (>= 0.5 = down)    |
| `td_lampara`              | Estado de la lámpara desde `/project1/estado_dispositivos` (0/1), opcional |

---

## Adaptación local: protocolo y latencia (TD 1.5.0)

Esta sección recoge los cambios hechos en `componentes/principal.toe` y en el bloque de comunicación de `UI/mando_base.html` para que los mandos respondan sin saltos (~30 ms de ciclo completo). **Son requisitos del proyecto actual; no los reviertas.**

### Bloque `Output` obligatorio en los HTML

Copiar tal cual de `UI/mando_base.html` (cambiando la etiqueta del `console.error` por el nombre del archivo):

```js
const TD_OUTPUT_URL = 'http://localhost:9980/output';
window._tdInput = {};
window._tdPush = function(channels) { window._tdInput = channels; };

const Output = (() => {
  let _values = {}, _last = '';
  let _inFlight = false, _retryAt = 0, _retryDelay = 500, _errorReported = false;
  return {
    set(k, v)   { _values[k] = v; },
    setAll(obj) { Object.assign(_values, obj); },
    clear()     { _values = {}; },
    _flush() {
      const s = JSON.stringify(_values);
      if (s === _last || _inFlight || Date.now() < _retryAt) return;
      _inFlight = true;
      fetch(TD_OUTPUT_URL, { method:'POST', headers:{'Content-Type':'text/plain'}, body:s })
        .then(response => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          _last = s;
          _retryDelay = 500;
          _errorReported = false;
        })
        .catch(error => {
          _retryAt = Date.now() + _retryDelay;
          _retryDelay = Math.min(_retryDelay * 2, 5000);
          if (!_errorReported) {
            console.error('[mando_base] No se pudieron enviar los controles a TouchDesigner:', error);
            _errorReported = true;
          }
        })
        .finally(() => { _inFlight = false; });
    }
  };
})();
```

`_inFlight` evita acumular peticiones; `_retryAt`/`_retryDelay` (500 → 1000 → 2000 → 5000 ms) evitan saturar TD si el servidor falla. **Ojo:** si aparecen saltos de ~500/1000/2000 ms al arrastrar un fader, significa que los `fetch` están fallando (normalmente por CORS), no que `select1` vaya lento.

### Lado TouchDesigner (no editable desde el HTML)

En `componentes/principal.toe`, dentro de `/project1/VIBE_CONTROLER_BASIC`:

- `webserver1_callbacks`: las cabeceras CORS deben ir como **claves de primer nivel** de `response` en los bloques `OPTIONS` (204) y `POST` (200), además del `response['headers']` original:
  ```python
  response['Access-Control-Allow-Origin'] = '*'
  response['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
  response['Access-Control-Allow-Headers'] = 'Content-Type'
  ```
  TD 1.5.0 serializa `response['headers']` como una cabecera literal `headers: {...}` y **no emite `Access-Control-Allow-Origin`**; sin las claves de primer nivel, el navegador rechaza el `fetch` y el HTML entra en el backoff indicado arriba.
- `webrender1`: `url = 'mandos/UI/mando_danza.html'` (interfaz activa; se cambia con el parámetro *UI HTML Source*), `maxrenderrate = 30`, `numbuffers = 5`, `active = True`.
- `execute1.onFrameEnd`: solo llama a `webrender1.executeJavaScript('window._tdPush(...)')` cuando cambian `td_resX`, `td_resY`, `td_lselect`, `td_u`, `td_v` o `td_lampara` (estado de `/project1/estado_dispositivos`); usa `last.get(...)` en la comparación para tolerar caches antiguas; `u`/`v` se redondean a 4 decimales, `lselect` se normaliza a `0.0`/`1.0`, y el movimiento del puntero se limita a ~30 Hz (1 de cada 2 frames) para igualar al Web Render. Clics, cambios de resolución y el primer envío van sin retardo. Guarda su cache en `me.storage` bajo `td_push_last`, `td_push_frame`, `td_push_count`.
- **No dejar objetos no serializables en `.storage`** (`TextIOWrapper`, `run`, referencias a OP): TD serializa el storage al hacer `project.save()` y emite el warning `cannot pickle ...`. Usar variables locales o limpiar las claves antes de guardar.

Presupuesto medido: `fetch` → callback ~2–18 ms, `_tdPush` → `POST` ~30 ms, `POST` → `table_output` → `datto1` → `out2` → `select1` ~14 ms (mismo frame que `out2`).

### Mandos con estado de dispositivo (patrón sin bucles)

En `UI/mando_danza.html`, el botón ON/OFF separa **estado** y **acción** para que el estado real devuelto por Zigbee (`td_lampara`) no reenvíe comandos a TD:

- `M1`: estado del botón (reflejo de `td_lampara`), **no se usa como disparador** en `enrutador_callbacks`.
- `M2`: pulso de ~120 ms generado **solo al hacer clic**; TD decide `lampara/on` o `lampara/off` según `/project1/estado_dispositivos`.
- `T1`: pulso de ~120 ms que dispara `lampara/toggle` por flanco de subida.
- `S1`: fader 0..1.

No leer `M1`/`M2`/`T1` de vuelta desde TD en el HTML: son salidas y provocarían realimentación.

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
