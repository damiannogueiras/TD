# AGENTS.md

TouchDesigner + MediaPipe + YOLO interactive projects for object theater and/or dance. Repo language (docs, code comments) is Spanish — keep it that way.

## Environment

- TouchDesigner's embedded Python is **3.11**, so all project code targets Python 3.11. Use the repo venv `venvTD311` (activate: `source venvTD311/bin/activate`). Don't `pip install` into system Python or other versions.
- Installed there: `mediapipe==0.10.14`, `python-osc==1.10.2`, `ultralytics`, `opencv`, `numpy`. `requirements.txt` is unpinned, but the README warns other mediapipe/python-osc versions "pueden dar problemas" — keep mediapipe at 0.10.14.
- YOLO training/inference runs on **Apple Silicon GPU** (`device="mps"`). Don't change to `cpu` or `cuda`.

## Four code paths — don't confuse them

- **MediaPipe OSC streamers** (`scripts/pipe/pipe_pose.py`, `scripts/pipe/pipe_hand.py`, `scripts/pipe/pipe_deteccion.py`): run in the venv outside TD. They open a webcam (tries indices 0–3, quits if none), process frames with MediaPipe, and send OSC to `127.0.0.1:7000`. No CLI args; no `if __name__ == "__main__"` guard — importing them triggers camera/loop side effects. Quit with `q`.
- **YOLO detection scripts** (`scripts/yolo/yolo_test.py`, `scripts/yolo/yolo_aviador.py`): standalone scripts that combine YOLO object detection with OSC to TD. They load custom-trained or zero-shot YOLO models, detect flat puppet figures on the theater table via webcam, and send normalized coordinates by OSC.
- **Zigbee device control** (`scripts/zigbee/`): standalone processes that drive real devices (currently a lamp) from TD via bidirectional OSC. See its own section below.
- **Samples Embedded TD scripts** (`proyectos/samples/mp_Particle/pose2chop.py`, `proyectos/samples/mp_Pop/silueta.py`): the same-named `.py` files are pasted into Script DATs inside TD components (referenced from `proyectos/samples/mp_Particle/pose2chop.tox` and `proyectos/samples/mp_Pop/danzaPop.toe`). They use the TD Python API (`scriptOp`, `me`, `numpyArray(delayed=True)`) and can't run standalone. If you change a `.py`, the copy embedded in the `.toe`/`.tox` does NOT update — it must be re-pasted inside TouchDesigner.

## YOLO: custom model training pipeline

The project trains custom YOLOv8n-seg models to detect flat puppet figures (e.g. "aviador") in a top-down theater table view.

- **Dataset locations**: `train/dataset_aviador/` (1 class, "aviador") and `train/dataset_3obj/` (3 classes) — Ultralytics YOLO format, sourced from Roboflow (`data.yaml` defines splits and class names). `train/entrenar.py` currently reads `dataset_3obj/data.yaml`; `train/README.md` documents the `aviador` dataset.
- **Training script**: `train/entrenar.py` — loads `yolov8n-seg.pt` as base, trains with `device="mps"`, `imgsz=640`, `batch=8`, `epochs=100`, `patience=25`. Uses `cache="disk"`.
- **Trained weights**: `runs/segment/train-3obj/weights/best.pt` (also `runs/segment/train-aviador/weights/`) — the model `scripts/yolo/yolo_aviador.py` intends to load. After retraining, verify the path exists.
- **Base model files in repo root** (`yoloe-26s-seg.pt`, `yolov8n-seg.pt`, `yolov8s-seg.pt`) are starting weights, NOT trained models. Don't confuse them with `runs/segment/train-3obj/weights/best.pt`.
- **Adding a new puppet class**: capture images → upload to Roboflow → label with bounding boxes (polygons optional, don't add much) → export as Ultralytics YOLO → unzip into `train/dataset_aviador/` → update `data.yaml` → run `train/entrenar.py`.
- **Validation set**: needs at least 10–15 images for stable metrics. Current split is 90/10 train/val.

## YOLO detection scripts

Two different models with different OSC routes — don't mix them up:

### `scripts/yolo/yolo_aviador.py` — custom-trained model
- Intends to load `runs/segment/train-3obj/weights/best.pt`.
- Uses `model.track()` with `persist=True` for object tracking across frames.
- Sends `/objeto/{clase}/centro` → `[x_norm, y_norm]` (center of bounding box, normalized 0–1).
- Has a "memory" feature: holds last known position for `MAX_FRAMES_SIN_DETECCION=30` frames when object is lost.
- Detection classes are `CLASES_OBJETIVO = {"aviador", "van", "moon"}` (3-class model).

### `scripts/yolo/yolo_test.py` — zero-shot YOLOE model
- Loads `yoloe-26s-seg.pt` (pre-trained, no custom training needed).
- Uses `model.set_classes([CLASE_OBJETIVO])` to limit detection to a single class (currently `"cup"`).
- Uses `model.predict()` with 2x upscaling (`escala_inferencia=2.0`) and `imgsz=1920` for small objects.
- Sends `/objeto/{clase}/coordenadas` → `[x_norm, y_norm, confianza]`.

Both scripts: camera indices 0–3, quit with `q`, send OSC to `127.0.0.1:7000`.

⚠️ Known breakage after the move into `scripts/yolo/`: both scripts still use `BASE_DIR = Path(__file__).resolve().parent.parent`, which now resolves to `scripts/` instead of the repo root, so `yoloe-26s-seg.pt` and `runs/.../best.pt` are looked up in the wrong place. Use `.parent.parent.parent` (or an explicit repo-root constant) before running them.

## Zigbee: devices as controllers (`scripts/zigbee/`)

Zigbee devices (currently a lamp) are another control path for TD. The Zigbee code runs as processes independent of TouchDesigner. Full procedure in `scripts/zigbee/README.md`.

- Coordinator: Sonoff dongle (EFR32) with `bellows` + `zigpy`. Config in both `config.py` and `lampara.py`: `PUERTO=/dev/cu.usbserial-3130`, `CANAL=15`, `BASE_DATOS=zigbee.db` (run commands from the repo root so both programs share the same network DB), `CLUSTER_ONOFF=0x0006`. The lamp is found by NWK address `0xFF47`.
- Pairing: `python scripts/zigbee/config.py pair` opens the network for 120 s (`--segundos` to change it); `devices` lists paired devices; `on|off|toggle --dispositivo 0x1234` sends test commands (IEEE, NWK, manufacturer or model).
- `lampara.py`: keeps the connection open, does **not** form a new network, requires an interactive terminal and an already paired device in `zigbee.db`. Local keys: `1` on, `2` toggle, `0` off, `q` quit. Keep the process open while using OSC.
- Bidirectional OSC uses **different ports**: TD receives on `127.0.0.1:10000` (`oscinTD`) and sends to `127.0.0.1:10001` (`oscoutZigbee`), where `lampara.py` listens. This is the central-node setup in `componentes/principal.toe` (the old 7000/7001 ports are only in `scripts/zigbee/samples/`).
- TD → `lampara.py` (UDP `10001`): only `/lampara/on`, `/lampara/toggle`, `/lampara/off` with numeric `1` (`0` is ignored).
- `lampara.py` → TD (UDP `10000`): `/lampara/estado` with `1`/`0` reports the real `on_off` attribute read after each command (including local key presses).
- State in TD: `tableDAT` `/project1/estado_dispositivos` (one row per device, columns `dispositivo`, `on_off`, `origen`), updated by `enrutador_callbacks` on `/lampara/estado` edges and optimistically on outgoing commands; `execute1` pushes `td_lampara` to the HTML mando so the ON/OFF button mirrors real state without echoing commands back.
- `osc_test.py` listens on `127.0.0.1:7001` (old sample port, not used with `principal.toe`).
- Pose/HTML/keyboard control in `componentes/principal.toe`: `scripts/pipe/pipe_pose.py` sends `/pose/mano_derecha_estirada` to port 10000; `enrutador` (Script CHOP) + `enrutador_callbacks` detect rising edges from pose and `T1`, and `M2` from the HTML ON/OFF button, emitting single-frame pulses named directly `lampara/on`, `lampara/toggle`, `lampara/off` via `rename1` (pass-through) into `oscoutZigbee` (10001). `oscoutTD` is disconnected.
- `ha_api.py`: alternative control via Home Assistant (entity `light.switch_hall`), with `HA_URL`/`HA_TOKEN` in a `.env` next to the script; actions `on`, `off`, `devices`. Needs `websockets`.

## OSC protocol (pipe_*.py, yolo_*.py and zigbee/lampara.py → TD, port 7000)

**MediaPipe routes:**
- `/pose/landmarks` — flat list of `x,y,z` for all 33 pose landmarks (99 floats)
- `/pose/estado` — string: `SIN_PERSONA | DE_PIE | INCLINADO | OTRA`
- `/pose/mano_derecha_estirada` — `[1.0]` / `[0.0]`
- `/mano/{left|right}/grasper` — hand aperture `[0..1]`
- `/mano/{left|right}/indice` — `[x, y]` of index fingertip

**YOLO routes:**
- `/objeto/{clase}/centro` — `[x_norm, y_norm]` (from `yolo_aviador.py`)
- `/objeto/{clase}/coordenadas` — `[x_norm, y_norm, confianza]` (from `yolo_test.py`)

**Zigbee routes:**
- TD → `lampara.py` (UDP `10001`): `/lampara/on` | `/lampara/toggle` | `/lampara/off` with `1`
- `lampara.py` → TD (UDP `10000`): `/lampara/estado` with `1` | `0` (real OnOff state)

## Binary assets

`.toe` and `.tox` files are **compressed binary** — do not try to edit/parse them as text (they contain the embedded scripts). Projects live in `proyectos/` (`osc_lampara.toe`, `osc_test.toe`, `ElViaje/`, `Demo Project/`, `samples/`), with `ableton.toe` still at the repo root. Sub-project media (`.mov`, `.gif`, `.webm`) is large and tracked on purpose.

## Git hygiene

`.gitignore` covers `.idea`, `venv*`, `node_modules`, `modules`, `runs`, `train/dataset*`, `*.pt` and `mobileclip2_b.ts`, but not `__pycache__/` or media files. Note the repo is mid-migration: old root-level paths show as deleted in `git status` while `proyectos/` and `scripts/` are untracked.
