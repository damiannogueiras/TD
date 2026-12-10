'''
Script básico para capturar la posición de las manos usando MediaPipe y enviar los datos a TouchDesigner mediante OSC.
'''

import time
import traceback

import cv2
import mediapipe as mp
from pythonosc import udp_client


def debug(message):
    print(f"[DEBUG] {time.strftime('%H:%M:%S')} - {message}", flush=True)


# 1. Inicializar la cámara (cenital o apuntando a la mesa)
# Si usas una webcam USB externa, cambia el índice según la cámara disponible.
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

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

# 2. Configurar MediaPipe Hands
mp_hands = mp.solutions.hands
try:
    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=2,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7,
    )
    debug("MediaPipe Hands inicializado correctamente.")
except Exception as exc:
    debug(f"Error al inicializar MediaPipe Hands: {exc}")
    traceback.print_exc()
    raise SystemExit(1)

mp_drawing = mp.solutions.drawing_utils

# 3. Configurar el cliente OSC para enviar los datos a TouchDesigner (localhost:7000)
try:
    cliente_osc = udp_client.SimpleUDPClient("127.0.0.1", 7000)
    debug("Cliente OSC inicializado correctamente en 127.0.0.1:7000.")
except Exception as exc:
    debug(f"Error al inicializar cliente OSC: {exc}")
    traceback.print_exc()
    cliente_osc = None

print("Iniciando captura de manos para Títeres... Presiona 'q' para salir.")
frame_count = 0
no_hand_count = 0

while cap.isOpened():
    try:
        success, frame = cap.read()
        frame_count += 1

        if not success or frame is None:
            # debug(f"Frame {frame_count}: no se pudo leer la imagen de la cámara.")
            break

        # if frame_count % 30 == 0:
            # debug(f"Frame {frame_count}: resolución {frame.shape[1]}x{frame.shape[0]}")

        # Voltear el frame horizontalmente por comodidad visual (efecto espejo natural)
        frame = cv2.flip(frame, 1)

        # Convertir la imagen de BGR a RGB (requerido por MediaPipe)
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Procesar la imagen con MediaPipe
        # debug(f"Frame {frame_count}: procesando detección con MediaPipe...")
        results = hands.process(frame_rgb)

        if results is None:
            pass
            #debug(f"Frame {frame_count}: MediaPipe devolvió resultados nulos.")
        elif results.multi_hand_landmarks and results.multi_handedness:
            # debug(f"Frame {frame_count}: se detectaron {len(results.multi_hand_landmarks)} manos.")
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                # debug(f"Frame {frame_count}: mano {idx} landmarks={len(hand_landmarks.landmark)}")

                if idx >= len(results.multi_handedness):
                    #debug(f"Frame {frame_count}: mano {idx} sin handedness asociado.")
                    continue

                hand_label = results.multi_handedness[idx].classification[0].label
                # debug(f"Frame {frame_count}: mano {idx} identificada como {hand_label}.")

                if len(hand_landmarks.landmark) < 21:
                    # debug(f"Frame {frame_count}: número de landmarks insuficiente para {hand_label}.")
                    continue

                punta_indice_x = hand_landmarks.landmark[8].x
                punta_indice_y = hand_landmarks.landmark[8].y
                
                #debug(
                #    f"Frame {frame_count}: mano {idx} ({hand_label}) "
                #    f"- índice = ({punta_indice_x:.4f}, {punta_indice_y:.4f})"
                #)

                if cliente_osc is not None:
                    try:
                        cliente_osc.send_message(
                            f"/mano/{hand_label.lower()}/indice",
                            [punta_indice_x, punta_indice_y],
                        )
                        # debug(f"Frame {frame_count}: OSC enviado a /mano/{hand_label.lower()}/indice")
                    except Exception as exc:
                        debug(f"Frame {frame_count}: error enviando OSC para {hand_label}: {exc}")
                        traceback.print_exc()
                else:
                    pass
                    # debug(f"Frame {frame_count}: cliente OSC no inicializado; no se envía nada.")

                mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
        else:
            no_hand_count += 1
            # if no_hand_count % 20 == 0 or no_hand_count <= 3:
            #     debug(f"Frame {frame_count}: no se detectan manos en esta iteración ({no_hand_count} veces seguidas).")

        # Mostrar la ventana local de control (para ajustar la cámara de la mesa)
        cv2.imshow("Control - Teatro de Objetos (MediaPipe)", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            debug("Salida solicitada por el usuario con la tecla 'q'.")
            break

    except Exception as exc:
        debug(f"ERROR general en el bucle principal: {exc}")
        traceback.print_exc()
        break

cap.release()
cv2.destroyAllWindows()
debug("Script finalizado correctamente.")