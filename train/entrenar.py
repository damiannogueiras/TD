from pathlib import Path

import yaml
from ultralytics import YOLO


BASE_DIR = Path(__file__).resolve().parent
DATASET_CONFIG = BASE_DIR / "dataset_3obj" / "data.yaml"
FORMATOS_IMAGEN = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def limpiar_cache(directorioimagenes):
    """Elimina archivos .npy de cache de entrenamientos anteriores."""
    eliminados = 0
    for archivo in directorioimagenes.glob("*.npy"):
        archivo.unlink()
        eliminados += 1
    if eliminados > 0:
        print(f"[cache] Eliminados {eliminados} archivos .npy de {directorioimagenes}", flush=True)


def mostrar_progreso(trainer):
    """Muestra un resumen legible al terminar cada epoca."""
    epoca = trainer.epoch + 1
    total_epocas = trainer.epochs
    metricas = trainer.metrics or {}
    perdidas = [
        f"{nombre.split('/')[-1]}={metricas[nombre]:.4f}"
        for nombre in ("train/box_loss", "train/cls_loss", "train/dfl_loss")
        if nombre in metricas
    ]
    resultados = [
        f"{nombre.split('/')[-1]}={metricas[nombre]:.4f}"
        for nombre in ("metrics/precision(M)", "metrics/recall(M)", "metrics/mAP50(M)")
        if nombre in metricas
    ]
    resumen = " ".join(perdidas + resultados)
    print(f"[progreso] Epoca {epoca}/{total_epocas} {resumen}".rstrip(), flush=True)


if not DATASET_CONFIG.is_file():
    raise FileNotFoundError(f"No existe la configuracion del dataset: {DATASET_CONFIG}")

with DATASET_CONFIG.open(encoding="utf-8") as archivo_dataset:
    dataset = yaml.safe_load(archivo_dataset)

directorios_faltantes = []
for particion in ("train", "val"):
    ruta = Path(dataset[particion])
    if not ruta.is_absolute():
        ruta = DATASET_CONFIG.parent / ruta
    imagenes = [archivo for archivo in ruta.glob("*") if archivo.suffix.lower() in FORMATOS_IMAGEN]
    directorio_labels = ruta.parent / "labels"
    etiquetas = {archivo.stem for archivo in directorio_labels.glob("*.txt")}
    imagenes_sin_etiqueta = [archivo for archivo in imagenes if archivo.stem not in etiquetas]
    if not ruta.is_dir() or not imagenes:
        directorios_faltantes.append(f"{particion}: {ruta}")
    elif imagenes_sin_etiqueta:
        directorios_faltantes.append(
            f"{particion}: faltan etiquetas para {len(imagenes_sin_etiqueta)} imagenes "
            f"en {directorio_labels}"
        )

if directorios_faltantes:
    faltantes = "\n".join(f"  - {ruta}" for ruta in directorios_faltantes)
    raise FileNotFoundError(
        "Faltan directorios obligatorios del dataset:\n"
        f"{faltantes}\n"
        "Revisa las rutas train/ y val/ de data.yaml."
    )

val_ruta = Path(dataset["val"])
if not val_ruta.is_absolute():
    val_ruta = DATASET_CONFIG.parent / val_ruta
val_imagenes = [archivo for archivo in val_ruta.glob("*") if archivo.suffix.lower() in FORMATOS_IMAGEN]
if len(val_imagenes) < 10:
    print(
        f"[aviso] La validacion solo tiene {len(val_imagenes)} imagenes; "
        "usa al menos 10-15 para metricas estables.",
        flush=True,
    )

print(f"[inicio] Dataset: {DATASET_CONFIG}", flush=True)

# Limpiar cache de entrenamientos anteriores (evita interferencias).
train_dir = DATASET_CONFIG.parent / "train" / "images"
val_dir = DATASET_CONFIG.parent / "valid" / "images"
limpiar_cache(train_dir)
limpiar_cache(val_dir)

print("[inicio] Cargando modelo base yolov8n-seg.pt...", flush=True)

# Configuracion original que funciono (88.69% mAP50).
model = YOLO("yolov8n-seg.pt")
model.add_callback("on_train_epoch_end", mostrar_progreso)

results = model.train(
    data=str(DATASET_CONFIG),
    epochs=100,
    imgsz=640,
    device="mps",
    batch=8,
    cache="disk",
    workers=4,
    patience=25,
    close_mosaic=10,
    augment=False,
    mosaic=1.0,
    mixup=0.0,
    copy_paste=0.0,
    fliplr=0.5,
    translate=0.1,
    scale=0.5,
    hsv_h=0.015,
    hsv_s=0.7,
    hsv_v=0.4,
    cls_pw=0.0,
    seed=0,
    deterministic=False,
    verbose=True,
)

print(f"[fin] Entrenamiento completado. Resultados: {results.save_dir}", flush=True)