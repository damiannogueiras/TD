# Control de una lámpara Zigbee desde TouchDesigner

Este módulo conecta un coordinador Zigbee Sonoff (EFR32) a una lámpara y permite
controlarla desde TouchDesigner mediante OSC. El código de control Zigbee se
ejecuta como un proceso independiente de TouchDesigner.

## Configuración de la red

La configuración está definida en [config.py](./config.py) y también se usa en
[lampara.py](./lampara.py):

- `PUERTO`: puerto serie del coordinador. El valor inicial es
  `/dev/cu.usbserial-3130`; cámbialo en ambos archivos si el sistema asigna otro.
- `CANAL`: canal Zigbee `15`. El coordinador y los dispositivos deben estar en
  la misma red.
- `BASE_DATOS`: `zigbee.db`, donde Zigpy guarda la red y los dispositivos
  emparejados. Ejecuta los comandos desde la raíz del repositorio para usar
  `./zigbee.db` y mantener la misma base de datos en ambos programas.
- `CLUSTER_ONOFF`: `0x0006`, el cluster Zigbee utilizado para encender, apagar
  o alternar la lámpara.

El entorno del repositorio incluye las dependencias necesarias. Desde la raíz:

```bash
source venvTD311/bin/activate
```

### Emparejar y comprobar dispositivos

Abre la red durante 120 segundos:

```bash
python scripts/zigbee/config.py pair
```

Mientras la ventana está abierta, pon la lámpara en modo de emparejamiento
(normalmente, manteniendo pulsado su botón de reset durante 5–10 segundos).
Para cambiar la duración, por ejemplo a 60 segundos:

```bash
python scripts/zigbee/config.py pair --segundos 60
```

Lista los dispositivos guardados:

```bash
python scripts/zigbee/config.py devices
```

También se pueden enviar comandos de prueba desde la terminal, indicando el
dispositivo por dirección IEEE, dirección NWK, fabricante o modelo:

```bash
python scripts/zigbee/config.py on --dispositivo 0xFF47
python scripts/zigbee/config.py off --dispositivo 0xFF47
python scripts/zigbee/config.py toggle --dispositivo 0xFF47
```

## Uso de `lampara.py` con TouchDesigner

`lampara.py` busca la lámpara por la dirección NWK `0xFF47`. Primero debe estar
emparejada y guardada en la misma base de datos. El script no crea una red
nueva; si no encuentra la red, el dispositivo o el cluster OnOff, muestra un
error y termina.

1. Activa el entorno virtual y, desde la raíz del repositorio, inicia el script
   en una terminal interactiva:

   ```bash
   source venvTD311/bin/activate
   python scripts/zigbee/lampara.py
   ```

2. Configura los nodos OSC de TouchDesigner:
   - Un **OSC Out DAT** envía a `127.0.0.1:7001`, donde escucha `lampara.py`.
   - Un **OSC In DAT** escucha en el puerto `7000`, donde recibe los mensajes
     enviados por `lampara.py`.

   Por tanto, TouchDesigner y el script se comunican en ambos sentidos, pero
   usando puertos y mensajes distintos:

   | Sentido | Dirección OSC y argumento | Resultado |
   | --- | --- | --- |
   | TouchDesigner → `lampara.py` (UDP `7001`) | `/lampara` con cadena `a` | Encender |
   | TouchDesigner → `lampara.py` (UDP `7001`) | `/lampara` con cadena `s` | Alternar estado |
   | TouchDesigner → `lampara.py` (UDP `7001`) | `/lampara` con cadena `d` | Apagar |
   | TouchDesigner → `lampara.py` (UDP `7001`) | `/lampara/ka` con número `1` | Encender |
   | TouchDesigner → `lampara.py` (UDP `7001`) | `/lampara/ks` con número `1` | Alternar estado |
   | TouchDesigner → `lampara.py` (UDP `7001`) | `/lampara/kd` con número `1` | Apagar |
   | `lampara.py` → TouchDesigner (UDP `7000`) | `/lampara` con número `1` | Tecla `1`: encender |
   | `lampara.py` → TouchDesigner (UDP `7000`) | `/lampara` con número `2` | Tecla `2`: alternar |
   | `lampara.py` → TouchDesigner (UDP `7000`) | `/lampara` con número `0` | Tecla `0`: apagar |
   | `lampara.py` → TouchDesigner (UDP `7000`) | `/lampara/estado` con número `1` | Estado real: encendida |
   | `lampara.py` → TouchDesigner (UDP `7000`) | `/lampara/estado` con número `0` | Estado real: apagada |

   En las rutas de entrada `/lampara/ka`, `/lampara/ks` y `/lampara/kd`, `0` se
   ignora y `1` activa la acción. En la ruta de entrada `/lampara`, el argumento
   debe ser una cadena (`a`, `s` o `d`). En cambio, los mensajes de salida del
   script usan un número (`0`, `1` o `2`): TouchDesigner debe interpretarlos
   como notificaciones de las teclas pulsadas, no reenviarlos como comandos al
   mismo handler.

3. El flujo completo es:

   ```mermaid
   sequenceDiagram
       participant TD as TouchDesigner
       participant Script as lampara.py
       participant Lampara as Lampara Zigbee
       participant Terminal

       TD->>Script: OSC UDP 7001: /lampara "a"/"s"/"d" o /lampara/k* 1
       Script->>Lampara: Comando Zigbee OnOff
       Terminal->>Script: Tecla 1, 2 o 0
       Script-->>TD: OSC UDP 7000: /lampara 1, 2 o 0
       Script->>Lampara: Comando Zigbee OnOff
       Lampara-->>Script: Lectura del atributo on_off
       Script-->>TD: OSC UDP 7000: /lampara/estado 0 o 1
   ```

   Después de cada comando aceptado, `lampara.py` consulta el estado real del
   atributo OnOff y envía `/lampara/estado` con `1` si está encendida o `0` si
   está apagada. El mensaje `/lampara` con `0`, `1` o `2` sigue reservado para
   las acciones introducidas mediante una tecla local. `lampara.py` también
   acepta `q` para salir; mantén el proceso abierto mientras uses OSC.

Para comprobar qué mensajes llegan a TouchDesigner sin abrir el proyecto, se
puede ejecutar en otra terminal:

```bash
python scripts/zigbee/osc_test.py
```

Este servidor de prueba escucha en `127.0.0.1:7001`; úsalo en lugar del OSC Out
DAT de TouchDesigner, no al mismo tiempo, porque ambos necesitan ese puerto.

## Control por postura (MediaPipe + OSC)

`proyectos/osc_lampara.toe` también permite alternar la lámpara levantando la
mano derecha estirada. La detección corre fuera de TouchDesigner, ya que TD no
tiene MediaPipe instalado:

```bash
source venvTD311/bin/activate
python scripts/pipe/pipe_pose.py
```

El script envía `/pose/mano_derecha_estirada` con `1.0` o `0.0` al puerto `7000`,
donde ya escucha el OSC In CHOP `oscin1`. Dentro del proyecto:

- `pose_toggle` (Script CHOP) detecta el flanco de subida y emite un único pulso
  en el canal `ks` durante un frame (`CookLevel.ALWAYS` para que vuelva a `0`).
- `rename1` lo convierte en `lampara/ks` y `oscout1` lo envía al puerto `7001`;
  `lampara.py` interpreta `1` como alternar y `0` lo ignora.
- El mismo Script CHOP relee `keyboardin1` y conserva los canales `ka`, `ks` y
  `kd`, así que el control con `a`, `s`, `d` sigue funcionando.

Cada gesto produce un solo toggle. Para probar sin cámara se puede inyectar el
mensaje directamente:

```bash
python -c "from pythonosc import udp_client; udp_client.SimpleUDPClient('127.0.0.1',7000).send_message('/pose/mano_derecha_estirada',[1.0])"
```