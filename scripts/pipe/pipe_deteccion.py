import math
import time
import traceback

import cv2
import mediapipe as mp
from pythonosc import udp_client


def debug(message):
    print(f"[DEBUG] {time.strftime('%H:%M:%S')} - {message}", flush=True)


# 1) Abrimos la cámara principal del sistema.
# En algunos equipos la webcam se identifica como 0, 1, 2, etc.
# Si no funciona, se puede cambiar el índice de la cámara.
cap = None
for index in (0, 1, 2, 3):
    debug(f"Intentando abrir cámara con índice {index}...")
    cap = cv2.VideoCapture(index)
    if cap.isOpened():
        debug(f"Cámara abierta correctamente en índice {index}.")
        break
    debug(f"No se pudo abrir la cámara en índice {index}.")
    cap.release()
    cap = None

if cap is None or not cap.isOpened():
    debug("No se pudo abrir ninguna cámara disponible. Revisa el dispositivo y la conexión.")
    raise SystemExit(1)

# 2) Configuramos el detector de manos de MediaPipe.
# MediaPipe Hands devuelve landmarks para cada mano detectada.
mp_hands = mp.solutions.hands
try:
    hands = mp_hands.Hands(
        max_num_hands=2,                     # Permitimos detectar hasta 2 manos
        min_detection_confidence=0.7,       # Confianza mínima para detectar a mano
        min_tracking_confidence=0.7,        # Confianza mínima para seguir la mano frame a frame
    )
    debug("MediaPipe Hands inicializado correctamente.")
except Exception as exc:
    debug(f"Error al inicializar MediaPipe Hands: {exc}")
    traceback.print_exc()
    raise SystemExit(1)

# 3) Preparamos el cliente OSC para enviar datos a TouchDesigner.
# TouchDesigner suele escuchar en localhost en el puerto 7000.
try:
    cliente_osc = udp_client.SimpleUDPClient("127.0.0.1", 7000)
    debug("Cliente OSC inicializado correctamente en 127.0.0.1:7000.")
except Exception as exc:
    debug(f"Error al inicializar cliente OSC: {exc}")
    traceback.print_exc()
    cliente_osc = None


# 4) Función para medir la apertura de la mano.
# Se calcula la distancia media de las puntas de los dedos (4, 8, 12, 16, 20)
# respecto a la muñeca (landmark 0). Cuanto mayor sea el promedio, más abierta está la mano.
def calcular_apertura(landmarks):
    # Landmark 0 = muñeca
    # Los dedos que analizamos son: pulgar, índice, medio, anular y meñique
    # 4, 8, 12, 16, 20 son las puntas de los dedos.
    muñeca = landmarks[0]
    puntas = [4, 8, 12, 16, 20]

    distancia_total = 0
    for p in puntas:
        punto = landmarks[p]

        # Distancia euclídea en 2D entre la punta del dedo y la muñeca.
        # Se usa sqrt((dx)^2 + (dy)^2) para medir la separación.
        d = math.sqrt((punto.x - muñeca.x) ** 2 + (punto.y - muñeca.y) ** 2)
        distancia_total += d

    # Promedio de todas las distancias. Cuanto menor es el valor, más cerrada está la mano.
    promedio = distancia_total / 5.0
    return promedio


print("Iniciando detección del puño... Presiona 'q' para salir.")
frame_count = 0
no_hand_count = 0

# 5) Bucle principal del programa.
# Se procesa cada frame de la webcam para detectar manos y enviar datos por OSC.
while cap.isOpened():
    try:
        # Leemos un frame de la cámara.
        success, frame = cap.read()
        if not success or frame is None:
            debug(f"Frame {frame_count}: no se pudo leer la imagen de la cámara.")
            break

        frame_count += 1
        if frame_count % 30 == 0:
            debug(f"Frame {frame_count}: resolución {frame.shape[1]}x{frame.shape[0]}")

        # Volteamos el frame horizontalmente para que el usuario vea una imagen natural,
        # como un espejo del escenario o del espacio de trabajo.
        frame = cv2.flip(frame, 1)

        # Convertimos BGR->RGB porque MediaPipe trabaja en imágenes RGB.
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Procesamos la imagen con MediaPipe Hands.
        debug(f"Frame {frame_count}: procesando detección con MediaPipe...")
        results = hands.process(frame_rgb)

        if results is None:
            debug(f"Frame {frame_count}: MediaPipe devolvió resultados nulos.")
        elif results.multi_hand_landmarks and results.multi_handedness:
            debug(f"Frame {frame_count}: se detectaron {len(results.multi_hand_landmarks)} manos.")
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                hand_label = results.multi_handedness[idx].classification[0].label.lower()
                debug(f"Frame {frame_count}: mano {idx} detectada como {hand_label}.")

                valor_apertura = calcular_apertura(hand_landmarks.landmark)
                estado = "ABIERTO" if valor_apertura > 0.30 else "CERRADO"
                debug(
                    f"Frame {frame_count}: mano {idx} ({hand_label}) "
                    f"- apertura = {valor_apertura:.4f} -> {estado}"
                )

                # Sobrescribimos el frame con texto para ver la lectura en la captura.
                texto = f"{hand_label}: {estado} ({valor_apertura:.3f})"
                cv2.putText(
                    frame,
                    texto,
                    (20, 40 + idx * 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 255),
                    2,
                    cv2.LINE_AA,
                )

                # Enviamos el valor por OSC.
                # Ejemplo: /mano/left/grasper
                # Esto permite que TouchDesigner reciba el valor como un parámetro de control.
                if cliente_osc is not None:
                    try:
                        cliente_osc.send_message(f"/mano/{hand_label}/grasper", [valor_apertura])
                        debug(f"Frame {frame_count}: OSC enviado a /mano/{hand_label}/grasper")
                    except Exception as exc:
                        debug(f"Frame {frame_count}: error enviando OSC para {hand_label}: {exc}")
                        traceback.print_exc()
                else:
                    debug(f"Frame {frame_count}: cliente OSC no inicializado; no se envía nada.")
        else:
            no_hand_count += 1
            if no_hand_count % 20 == 0 or no_hand_count <= 3:
                debug(f"Frame {frame_count}: no se detectan manos en esta iteración ({no_hand_count} veces seguidas).")
            cv2.putText(
                frame,
                "No hay mano detectada",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
                cv2.LINE_AA,
            )

        # Mostramos la imagen en una ventana local para ajustar la cámara o revisar la detección.
        cv2.imshow("Control - Teatro de Títeres", frame)

        # Salimos con la tecla 'q'.
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            debug("Salida solicitada por el usuario con la tecla 'q'.")
            break

    except Exception as exc:
        debug(f"ERROR general en el bucle principal: {exc}")
        traceback.print_exc()
        break

# 6) Liberamos recursos al cerrar.
cap.release()
cv2.destroyAllWindows()
debug("Script finalizado correctamente.")