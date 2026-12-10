# PLANNING.md — Hoja de Ruta: Reconocimiento de Posturas (MediaPipe → OSC → KNN)

## Arquitectura general

```
pipe_pose.py (MediaPipe standalone + normalización Módulo 1)
   └─ OSC /pose/landmarks_norm (99 floats normalizados) ──> 127.0.0.1:7000
                                                               │
                                                  TouchDesigner (osc_basic.toe)
                                                               │
                                               ┌───────────────┴────────────────┐
                                               │                                │
                                 [Ensayo rápido: Wekinator]       [Definitivo: modelo KNN]
```

La captura de puntos clave ya existe: `pipe_pose.py` detecta los 33 landmarks del cuerpo con MediaPipe y los envía por OSC a TouchDesigner. El trabajo pendiente es el **etiquetado de datos** y el **modelo de clasificación**.

> La postura se describe con los landmarks normalizados (ver Módulo 1). Sin normalización, el KNN es sensible a la distancia/posición de la persona respecto a la cámara.

---

## Módulo 1 — Captura y normalización de landmarks

**Objetivo:** tener una representación estable de la pose, invariante a distancia y posición en pantalla.

- La normalización se hace **en el propio script** `pipe_pose.py` (fuente de verdad única), no en TD. Así la grabación (Módulo 2) y la inferencia (Módulo 5) consumen exactamente el mismo stream normalizado y no se desalinean.
- `pipe_pose.py` sigue enviando los 99 valores crudos por `/pose/landmarks` y añade un mensaje nuevo `/pose/landmarks_norm` con los landmarks normalizados por fotograma:
  1. Centrar respecto a la cadera (landmark 23/24, punto medio).
  2. Escalar por una longitud de referencia del cuerpo (p. ej. distancia hombro a cadera) para hacerla invariante a la distancia.
  3. Alinear/rotar opcionalmente para invariar a la orientación horizontal.
- En TD solo se recibe `/pose/landmarks_norm` y se pasa al Dataset Builder (Módulo 2) y al modelo (Módulos 3/5); no hay lógica de normalización embebida en el `.toe`.

## Módulo 2 — Dataset Builder (grabación de ensayos → CSV)

**Objetivo:** construir el dataset etiquetado para entrenar el KNN.

- COMP en TD (sobre `osc_basic.toe`) con un botón por etiqueta (p. ej. `pose_neutra`, `pose_brazo_alto`, `pose_inclinado`, `pose_salto`).
- Cada pulsación graba N fotogramas (ventana deslizante) de los 99 landmarks **normalizados** + la etiqueta, en un DAT (Table DAT).
- Botón de exportación que vuelca el DAT a `dataset_posturas.csv` (cabecera: `x0,y0,z0,…,x32,y32,z32,etiqueta`).
- Los CSV se guardan en el repo (p. ej. `data/dataset_posturas.csv`); `.gitignore` debe incluir los CSV de ensayo si se quiere evitar basura.

## Módulo 3 — Puente Wekinator (iteración rápida en ensayos)

**Objetivo:** prototipar y ajustar posturas en vivo sin reentrenar a mano. **Wekinator** permite hacer *training* en tiempo real mientras el usuario hace la postura.

- En TD: `OSC Out CHOP` que reenvíe los landmarks normalizados a Wekinator (por defecto Wekinator escucha en `127.0.0.1:6448`).
- En Wekinator: modelo **KNN** (o DTW), entradas = 99 floats, salidas = 1 a 10 clases.
- En TD: `OSC In CHOP` (por defecto Wekinator envía por `127.0.0.1:6449`) para recibir la clase predicha y activar los visuals.
- Este puente es temporal: sirve para validar clases y recoger etiquetas de forma interactiva; el Módulo 4 lo sustituye en producción.

## Módulo 4 — Modelo definitivo con scikit-learn (KNN)

**Objetivo:** entrenar el clasificador con el CSV del Módulo 2.

- Script Python fuera de TD, en `venvTD311` (instalar antes: `pip install scikit-learn joblib`).
- Pipeline:
  1. `pd.read_csv` del CSV (o `csv` de stdlib).
  2. Separar features (99 columnas) y etiqueta.
  3. `train_test_split` + `StandardScaler` (importante para KNN).
  4. KNN (`KNeighborsClassifier`) con `cross_val_score` para elegir `k` y `weights`.
  5. Guardar modelo + escalador con `joblib` (`.joblib`) en el repo.
- Evaluar con matriz de confusión; iterar añadiendo más muestras al CSV si hay solapamiento entre clases.

## Módulo 5 — Inferencia e integración visual en vivo

**Objetivo:** producción sin Wekinator: el modelo corre localmente.

- Cargar `.joblib` (modelo + escalador) al arrancar TD (en `onStart` o Script DAT).
- Por cada frame entrante de `/pose/landmarks_norm`: escalar (StandardScaler) → `model.predict()` → activar parámetros visuales/audio por clase.
- Nota: scikit-learn debe ser importable desde el Python de TD (añadir `sys.path` del venv `venvTD311` si TD no lo ve). Alternativa standalone: un script con OSC In que clasifique y devuelva la clase por OSC a TD.
- Fallback: si el modelo no encuentra ninguna clase con confianza suficiente (margen de `predict_proba` bajo), emitir `SIN_POSTURA`.

---

## Checklist de dependencias

- [ ] `pip install scikit-learn joblib` en `venvTD311`
- [ ] Wekinator instalado (solo para ensayos, Módulo 3)
- [ ] Normalización compartida entre Módulo 2 y Módulo 5 (mismo código)
- [ ] `dataset_posturas.csv` con varias muestras por clase
