from pathlib import Path
import time

import cv2
from pythonosc import udp_client
from ultralytics import YOLO


BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODEL_CANDIDATES = (
	BASE_DIR / "runs" / "segment" / "train-3obj" / "weights" / "best.pt",
)
CLASES_OBJETIVO = {"aviador", "van", "moon"}
DISPOSITIVO = "mps"
CONFIDENCE = 0.4
ESCALA_INFERENCIA = 1.0
MAX_FRAMES_SIN_DETECCION = 30


def abrir_camara():
	for indice in (0, 1, 2, 3):
		print(f"Intentando abrir cámara con índice {indice}...", flush=True)
		camara = cv2.VideoCapture(indice)
		if camara.isOpened():
			print(f"Cámara abierta correctamente en índice {indice}.", flush=True)
			return camara
		camara.release()

	print("No se pudo abrir ninguna cámara disponible.", flush=True)
	raise SystemExit(1)


MODEL_PATH = next((ruta for ruta in MODEL_CANDIDATES if ruta.is_file()), None)
if MODEL_PATH is None:
	rutas = "\n".join(f"  - {ruta}" for ruta in MODEL_CANDIDATES)
	raise FileNotFoundError(f"No se encontró best.pt en estas rutas:\n{rutas}")

camara = abrir_camara()
camara.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

print(f"Cargando modelo: {MODEL_PATH}", flush=True)
modelo = YOLO(str(MODEL_PATH))
clases_faltantes = CLASES_OBJETIVO - set(modelo.names.values())
if clases_faltantes:
	raise ValueError(f"Faltan clases en el modelo: {clases_faltantes}. Disponibles: {modelo.names}")

cliente_osc = udp_client.SimpleUDPClient("127.0.0.1", 7000)
print(
	f"Iniciando detección de {sorted(CLASES_OBJETIVO)}. Presiona 'q' para salir.",
	flush=True,
)

numero_frame = 0
ultimo_resumen = time.perf_counter()
ultima_deteccion = {}
frames_sin_deteccion = {clase: 0 for clase in CLASES_OBJETIVO}

try:
	while camara.isOpened():
		correcto, frame = camara.read()
		if not correcto:
			break

		numero_frame += 1
		frame = cv2.flip(frame, 1)
		alto_frame, ancho_frame = frame.shape[:2]
		frame_inferencia = frame


		detecciones = 0
		confianza_maxima = 0.0
		clases_detectadas = set()
		for resultado in modelo.track(
			frame_inferencia,
			device=DISPOSITIVO,
			conf=CONFIDENCE,
			imgsz=640,
			max_det=len(CLASES_OBJETIVO),
			verbose=False,
            persist=True,
		):
			for caja in resultado.boxes:
				clase = modelo.names[int(caja.cls[0])]
				if clase not in CLASES_OBJETIVO:
					continue

				detecciones += 1
				clases_detectadas.add(clase)
				frames_sin_deteccion[clase] = 0
				confianza = float(caja.conf[0])
				confianza_maxima = max(confianza_maxima, confianza)
				track_id = int(caja.id[0]) if caja.id is not None else -1
				coords = [valor / ESCALA_INFERENCIA for valor in caja.xyxy[0].tolist()]
				x1, y1, x2, y2 = [int(valor) for valor in coords]
				x_centro = (coords[0] + coords[2]) / 2.0
				y_centro = (coords[1] + coords[3]) / 2.0
				x_norm = max(0.0, min(1.0, x_centro / ancho_frame))
				y_norm = max(0.0, min(1.0, y_centro / alto_frame))
				ultima_deteccion[clase] = (coords, track_id, confianza, x_norm, y_norm)

				cliente_osc.send_message(
					f"/objeto/{clase}/centro", [x_norm, y_norm]
				)
				# cliente_osc.send_message("/objeto/id", track_id)

				cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
				cv2.putText(
					frame,
					f"{clase} #{track_id} {confianza:.2f}",
					(x1, max(20, y1 - 10)),
					cv2.FONT_HERSHEY_SIMPLEX,
					0.6,
					(0, 255, 0),
					2,
				)

		for clase in CLASES_OBJETIVO - clases_detectadas:
			frames_sin_deteccion[clase] += 1
			if clase in ultima_deteccion and frames_sin_deteccion[clase] <= MAX_FRAMES_SIN_DETECCION:
				coords, track_id, confianza, x_norm, y_norm = ultima_deteccion[clase]
				detecciones += 1
				confianza_maxima = max(confianza_maxima, confianza)
				cliente_osc.send_message(
					f"/objeto/{clase}/centro", [x_norm, y_norm]
				)
				x1, y1, x2, y2 = [int(valor) for valor in coords]
				cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 165, 255), 2)
				cv2.putText(
					frame,
					f"{clase} #{track_id} memoria",
					(x1, max(20, y1 - 10)),
					cv2.FONT_HERSHEY_SIMPLEX,
					0.6,
					(0, 165, 255),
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
			f"Confianza maxima: {confianza_maxima:.3f} | umbral: {CONFIDENCE}",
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
				f"detecciones={detecciones} confianza_max={confianza_maxima:.3f}",
				flush=True,
			)
			ultimo_resumen = ahora

		cv2.imshow("Detección de aviador", frame)
		if cv2.waitKey(1) & 0xFF == ord("q"):
			break
finally:
	camara.release()
	cv2.destroyAllWindows()
