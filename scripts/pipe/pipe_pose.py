import math
import time
import traceback

import cv2
import mediapipe as mp
from pythonosc import udp_client


def debug(message):
    print(f"[DEBUG] {time.strftime('%H:%M:%S')} - {message}", flush=True)


def midpoint(a, b):
    return ((a.x + b.x) / 2.0, (a.y + b.y) / 2.0)


def distancia_2d(p1, p2):
    return math.hypot(p1.x - p2.x, p1.y - p2.y)


def mano_derecha_estirada(landmarks):
    """Devuelve (bool, detalle) para detectar si la mano derecha está extendida hacia la derecha."""
    if not landmarks or len(landmarks) < 33:
        return False, "SIN_PERSONA"

    right_shoulder = landmarks[12]
    right_elbow = landmarks[14]
    right_wrist = landmarks[16]
    right_index_tip = landmarks[20]

    v1x = right_elbow.x - right_shoulder.x
    v1y = right_elbow.y - right_shoulder.y
    v2x = right_wrist.x - right_elbow.x
    v2y = right_wrist.y - right_elbow.y

    norm1 = math.hypot(v1x, v1y)
    norm2 = math.hypot(v2x, v2y)
    if norm1 < 1e-6 or norm2 < 1e-6:
        return False, "BRAZO_NO_DETECTADO"

    cos_angle = (v1x * v2x + v1y * v2y) / (norm1 * norm2)
    angle = math.degrees(math.acos(max(-1.0, min(1.0, cos_angle))))

    brazo_longitud = math.hypot(right_wrist.x - right_shoulder.x, right_wrist.y - right_shoulder.y)
    mano_al_derecha = right_wrist.x > right_shoulder.x + 0.08 and right_index_tip.x > right_shoulder.x + 0.04
    estirada = angle > 150 and brazo_longitud > 0.20 and mano_al_derecha

    return estirada, f"angle={angle:.1f} brazo={brazo_longitud:.3f}"


def clasificar_postura(landmarks):
    if not landmarks or len(landmarks) < 33:
        return "SIN_PERSONA"

    nose = landmarks[0]
    left_shoulder = landmarks[11]
    right_shoulder = landmarks[12]
    left_hip = landmarks[23]
    right_hip = landmarks[24]
    left_knee = landmarks[25]
    right_knee = landmarks[26]

    shoulders = midpoint(left_shoulder, right_shoulder)
    hips = midpoint(left_hip, right_hip)

    if abs(shoulders[0] - hips[0]) > 0.18:
        return "INCLINADO"

    if nose.y < shoulders[1] and left_knee.y > left_hip.y and right_knee.y > right_hip.y:
        return "DE_PIE"

    return "OTRA"


# 1) Abrimos la cámara.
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

# 2) Inicializamos MediaPipe Pose.
mp_pose = mp.solutions.pose
try:
    pose = mp_pose.Pose(
        static_image_mode=False,
        model_complexity=1,
        smooth_landmarks=True,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6,
    )
    debug("MediaPipe Pose inicializado correctamente.")
except Exception as exc:
    debug(f"Error al inicializar MediaPipe Pose: {exc}")
    traceback.print_exc()
    raise SystemExit(1)

mp_drawing = mp.solutions.drawing_utils

# 3) Cliente OSC hacia TouchDesigner.
try:
    cliente_osc = udp_client.SimpleUDPClient("127.0.0.1", 7000)
    debug("Cliente OSC inicializado correctamente en 127.0.0.1:7000.")
except Exception as exc:
    debug(f"Error al inicializar cliente OSC: {exc}")
    traceback.print_exc()
    cliente_osc = None

print("Iniciando detección de postura... Presiona 'q' para salir.")
frame_count = 0
no_person_count = 0

while cap.isOpened():
    try:
        success, frame = cap.read()
        if not success or frame is None:
            debug(f"Frame {frame_count}: no se pudo leer la imagen de la cámara.")
            break

        frame_count += 1
        #if frame_count % 30 == 0:
        #    debug(f"Frame {frame_count}: resolución {frame.shape[1]}x{frame.shape[0]}")

        # Espejo para facilitar la composición.
        frame = cv2.flip(frame, 1)

        # BGR -> RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Procesamos pose.
        results = pose.process(frame_rgb)

        if results.pose_landmarks:
            pose_landmarks = results.pose_landmarks.landmark

            # Dibujo de la pose en el frame.
            mp_drawing.draw_landmarks(
                frame,
                results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS,
                landmark_drawing_spec=mp_drawing.DrawingSpec(
                    color=(0, 255, 0), thickness=2, circle_radius=2
                ),
                connection_drawing_spec=mp_drawing.DrawingSpec(
                    color=(255, 255, 255), thickness=2, circle_radius=1
                ),
            )

            postura = clasificar_postura(pose_landmarks)
            mano_estirada, detalle = mano_derecha_estirada(pose_landmarks)
            #debug(f"Frame {frame_count}: postura = {postura} | mano derecha estirada = {mano_estirada} ({detalle})")

            # Enviar todos los landmarks por OSC como una lista plana.
            if cliente_osc is not None:
                try:
                    payload = []
                    for lm in pose_landmarks:
                        payload.extend([lm.x, lm.y, lm.z])

                    cliente_osc.send_message("/pose/landmarks", payload)
                    cliente_osc.send_message("/pose/estado", postura)
                    cliente_osc.send_message("/pose/mano_derecha_estirada", [1.0 if mano_estirada else 0.0])

                    debug(f"Frame {frame_count}: OSC enviado a /pose/landmarks, /pose/estado y /pose/mano_derecha_estirada")
                except Exception as exc:
                    debug(f"Frame {frame_count}: error enviando OSC: {exc}")
                    traceback.print_exc()

            # Añadimos texto visual para comprobar.
            estado_texto = "MANO DERECHA ESTIRADA" if mano_estirada else "NO"
            cv2.putText(
                frame,
                f"{estado_texto}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 255),
                2,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                f"POSTURA: {postura}",
                (20, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

            no_person_count = 0
        else:
            no_person_count += 1
            cv2.putText(
                frame,
                "No se detecta persona",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
                cv2.LINE_AA,
            )

        cv2.imshow("Control - Postura", frame)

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