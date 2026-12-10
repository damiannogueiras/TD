 # Documentación del Proceso: Entrenamiento y Detección del Títere "Aviador" con YOLO

Este documento recoge los pasos técnicos seguidos para entrenar un modelo de visión artificial personalizado capaz de detectar con total fiabilidad la figura de cartón del **aviador** (de 20 cm) en una mesa de teatro de objetos

---

## 1. Preparación del Dataset

* **Captura de imágenes:** Se tomaron 50 fotografías cenitales y en ángulo de la figura de cartón del aviador sobre la mesa de trabajo, simulando las condiciones reales de iluminación y sombras de la escena.
* **Resolución:** Las imágenes originales en alta resolución (4032x3024) fueron utilizadas directamente, ya que el framework de entrenamiento redimensiona de forma automática los fotogramas sin pérdida de proporción en las coordenadas.
* **Etiquetado:** Se subieron las imágenes a la plataforma **Roboflow**, donde se dibujaron cajas contenedoras (*bounding boxes*) ajustadas a todo el contorno de la figura del aviador. En principio se etiquetaron con polígonos, pero no aporta mucho y relantiza el proceso de etiquetado.
* **Split del dataset:** Se configuró un **90% de imágenes para entrenamiento** y un **10% para validación**, asegurando que el modelo aprenda a generalizar correctamente.
* **Exportación:** El dataset se empaquetó y descargó seleccionando el formato **Ultralytics YOLO**, listo para ser descomprimido en el entorno de desarrollo local.

---

## 2. Configuración y Entrenamiento Local 

El entrenamiento se ejecutó de forma local en el Mac mini M4 aprovechando la aceleración por hardware de la GPU mediante el backend de PyTorch (`device="mps"`).


### Ubicación de los Pesos Resultantes:

Una vez finalizado el entrenamiento, el sistema genera automáticamente un directorio estructurado de resultados. El archivo de pesos definitivo obtenido para la obra es:
`runs/segment/train/weights/best.pt`

---

## 3. Script Definitivo de Ejecución en Vivo

Este script (`entrenar.py`) unifica en un bucle paralelo la captura de la cámara cenital, la inferencia ultrarrápida del modelo entrenado (`best.pt`), el rastreo de los 21 puntos de las manos del titiritero (MediaPipe) y el envío de coordenadas por protocolo OSC (puerto `7000`) hacia TouchDesigner.

Observaión: las rutas de las imagenes hay que revisarlas en el `data.yaml`

---
