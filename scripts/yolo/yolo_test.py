from pathlib import Path
import time

import cv2
from pythonosc import udp_client
from ultralytics import YOLOE


BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODEL_PATH = BASE_DIR / "yoloe-26s-seg.pt"
CLASE_OBJETIVO = "cup"


# 1. Inicializar la cámara (cenital o apuntando a la mesa)
# Si usas una webcam USB externa, cambia el índice según la cámara disponible.
cap = None
for index in (0, 1, 2, 3):
    print(f"Intentando abrir cámara con índice {index}...")
    cap = cv2.VideoCapture(index)
    if cap.isOpened():
        print(f"Cámara abierta correctamente en índice {index}.")
        break
    print(f"No se pudo abrir la cámara en índice {index}.")
    cap.release()
    cap = None

if cap is None or not cap.isOpened():
    print("No se pudo abrir ninguna cámara disponible. Revisa el dispositivo y la conexión.")
    raise SystemExit(1)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
ancho_captura = 1280
alto_captura = 720

# 2. Cargar YOLOE y limitar la detección a cup, sin imagen de referencia.
if not MODEL_PATH.is_file():
    raise FileNotFoundError(f"No se encontro el modelo: {MODEL_PATH}")

model = YOLOE(str(MODEL_PATH))
model.set_classes([CLASE_OBJETIVO])

# 3. Configurar el cliente OSC para enviar las coordenadas a TouchDesigner
cliente_osc = udp_client.SimpleUDPClient("127.0.0.1", 7000)

print(
    f"Iniciando deteccion de '{CLASE_OBJETIVO}' con YOLOE-26... Presiona 'q' para salir."
)
numero_frame = 0
ultimo_resumen = time.perf_counter()

while cap.isOpened():
    success, frame = cap.read()
    if not success:
        break

    numero_frame += 1
    alto_frame, ancho_frame = frame.shape[:2]

    # Reflejar espejo opcional
    frame = cv2.flip(frame, 1)
    escala_inferencia = 2.0
    frame_inferencia = cv2.resize(
        frame,
        None,
        fx=escala_inferencia,
        fy=escala_inferencia,
        interpolation=cv2.INTER_CUBIC,
    )

    # Ampliar el frame ayuda cuando la figura ocupa pocos píxeles.
    results = model.predict(
        frame_inferencia,
        device="mps",
        verbose=False,
        conf=0.25,
        imgsz=1920,
        max_det=1,
    )

    # Procesar resultados detectados
    detecciones = 0
    confianza_maxima = 0.0
    for r in results:
        for box in r.boxes:
            detecciones += 1
            # Obtener coordenadas de la caja detectada en directo
            coords = box.xyxy[0].tolist()  # [x1, y1, x2, y2]
            coords = [coord / escala_inferencia for coord in coords]
            confianza = float(box.conf[0])
            clase = model.names[int(box.cls[0])]
            confianza_maxima = max(confianza_maxima, confianza)

            # Calcular el centroide del objeto para mapearlo limpiamente en TouchDesigner
            x_centro = (coords[0] + coords[2]) / 2.0
            y_centro = (coords[1] + coords[3]) / 2.0

            # Normalizar los valores entre 0.0 y 1.0 según la resolución de la cámara
            x_norm = x_centro / 1280.0
            y_norm = y_centro / 720.0

            # Enviar coordenadas y confianza en una ruta específica por clase.
            cliente_osc.send_message(
                f"/objeto/{clase}/coordenadas", [x_norm, y_norm, confianza]
            )

            # Dibujar visualmente el resultado en la pantalla de control local
            cv2.rectangle(
                frame,
                (int(coords[0]), int(coords[1])),
                (int(coords[2]), int(coords[3])),
                (0, 255, 0),
                2,
            )
            cv2.putText(
                frame,
                f"{clase} {confianza:.2f}",
                (int(coords[0]), int(coords[1] - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2,
            )

    cv2.putText(
        frame,
        f"Frame {numero_frame} | {ancho_frame}x{alto_frame} | detecciones: {detecciones}",
        (10, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 255),
        2,
    )
    cv2.putText(
        frame,
        f"Confianza maxima: {confianza_maxima:.3f} | umbral: 0.10 | max_det: 100 | imgsz: 1920",
        (10, 60),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 255),
        2,
    )

    ahora = time.perf_counter()
    if ahora - ultimo_resumen >= 1.0:
        print(
            f"DEBUG frame={numero_frame} tamano={ancho_frame}x{alto_frame} "
            f"detecciones={detecciones} confianza_max={confianza_maxima:.3f}"
        )
        ultimo_resumen = ahora

    # Ventana de depuración en local
    cv2.imshow("Test Visual Prompting - Teatro de Objetos", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()