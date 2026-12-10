#!/usr/bin/env python3
"""Controla la lámpara Zigbee en 0xFF47 manteniendo abierta la conexión."""
"""TODO: combinaciones de tecla para emparejar dispositivos y saber como está la red Zigbee."""

import asyncio
import os
import sys
import termios
import tty

from pythonosc import dispatcher, osc_server, udp_client
import zigpy.config
import zigpy.exceptions
from bellows.zigbee.application import ControllerApplication


PUERTO = "/dev/cu.usbserial-3130"
BASE_DATOS = "zigbee.db"
CANAL = 15
DIRECCION_NWK = 0xFF47
CLUSTER_ONOFF = 0x0006
OSC_HOST = "127.0.0.1"
OSC_PORT = 7000
OSC_SERVER_HOST = "127.0.0.1"
OSC_SERVER_PORT = 7001


def hacer_config():
    """Construye la configuración Zigbee para el coordinador.

    Parámetros:
        Ninguno.

    Devuelve:
        dict: configuración sin validar para ControllerApplication.
    """
    return {
        zigpy.config.CONF_DEVICE: {
            zigpy.config.CONF_DEVICE_PATH: PUERTO,
        },
        zigpy.config.CONF_DATABASE: BASE_DATOS,
        zigpy.config.CONF_NWK: {
            zigpy.config.CONF_NWK_CHANNEL: CANAL,
        },
    }


def buscar_lampara(app):
    """Busca la lámpara por su dirección NWK.

    Parámetros:
        app: aplicación Zigpy con la red y los dispositivos cargados.

    Devuelve:
        El dispositivo con NWK 0xFF47, o None si no aparece en la red.
    """
    coordinator_ieee = app.state.node_info.ieee
    for device in app.devices.values():
        if device.ieee != coordinator_ieee and int(device.nwk) == DIRECCION_NWK:
            return device
    return None


def buscar_cluster_onoff(device):
    """Busca el cluster OnOff en los endpoints del dispositivo.

    Parámetros:
        device: dispositivo Zigpy en el que buscar.

    Devuelve:
        El cluster OnOff encontrado, o None si el dispositivo no lo expone.
    """
    for endpoint_id, endpoint in device.endpoints.items():
        if endpoint_id == 0:
            continue
        cluster = endpoint.in_clusters.get(CLUSTER_ONOFF)
        if cluster is not None:
            return cluster
    return None


def valor_para_tecla(tecla):
    """Convierte una tecla numérica local en un valor de control.

    Parámetros:
        tecla: carácter numérico leído del terminal.

    Devuelve:
        int | None: 0 (apagar), 1 (encender), 2 (toggle) o None si no coincide.
    """
    return {"0": 0, "1": 1, "2": 2}.get(tecla)


def accion_para_valor(valor):
    """Convierte un valor de control en un comando Zigbee.

    Parámetros:
        valor: entero normalizado desde OSC o generado por una tecla local.

    Devuelve:
        str | None: "off", "on", "toggle" o None si el valor no es válido.
    """
    return {0: "off", 1: "on", 2: "toggle"}.get(valor)


async def leer_y_enviar_estado(cluster, osc_client):
    """Lee el estado real de la lámpara y lo envía por OSC.

    Parámetros:
        cluster: cluster OnOff del dispositivo.
        osc_client: cliente UDP OSC hacia TouchDesigner.

    Devuelve:
        None.
    """
    try:
        estado, _ = await cluster.read_attributes(
            ["on_off"],
            allow_cache=False,
        )
    except (OSError, TimeoutError, zigpy.exceptions.ZigbeeException) as error:
        print(f"No se pudo leer el estado: {error}", flush=True)
        return

    encendido = estado.get("on_off")
    if encendido is None:
        print("Estado OnOff no disponible.", flush=True)
        return

    valor_estado = 1 if encendido else 0
    try:
        osc_client.send_message("/lampara/estado", valor_estado)
    except OSError as error:
        print(f"No se pudo enviar OSC /lampara/estado: {error}", flush=True)
    else:
        print(f"Estado real enviado: {valor_estado}.", flush=True)


def crear_dispatcher(cola):
    """Crea el dispatcher OSC para comandos recibidos por OSC.

    Parámetros:
        cola: asyncio.Queue donde se encolan los comandos validados.

    Devuelve:
        Dispatcher: dispatcher que acepta los mensajes /lampara con "a", "s" o "d",
            y /lampara/ka, /lampara/ks o /lampara/kd con un valor numérico.
    """
    osc_dispatcher = dispatcher.Dispatcher()
    valores_por_ruta = {
        "/lampara/ka": 1,
        "/lampara/ks": 2,
        "/lampara/kd": 0,
    }

    def recibir(address, *args):
        """Valida un mensaje OSC y encola la acción correspondiente.

        Parámetros:
            address: dirección OSC recibida.
            *args: argumentos OSC del mensaje.

        Devuelve:
            None.
        """
        if address in valores_por_ruta:
            if len(args) != 1 or isinstance(args[0], bool) or not isinstance(
                args[0], (int, float)
            ):
                print(
                    f"OSC ignorado: {address} requiere un único valor numérico "
                    f"0 o 1; recibido {args}.",
                    flush=True,
                )
                return
            if args[0] == 0:
                return
            if args[0] != 1:
                print(
                    f"OSC ignorado: {address} requiere el valor 0 o 1; "
                    f"recibido {args}.",
                    flush=True,
                )
                return
            valor = valores_por_ruta[address]
            etiqueta = address
        elif address == "/lampara" and len(args) == 1 and args[0] in ("a", "s", "d"):
            valor = {"d": 0, "a": 1, "s": 2}[args[0]]
            etiqueta = f"/lampara {args[0]}"
        else:
            print(
                f"OSC ignorado: se esperaba /lampara con 'a', 's' o 'd', "
                f"o /lampara/ka, /lampara/ks o /lampara/kd con 0 o 1; "
                f"recibido {address} {args}.",
                flush=True,
            )
            return

        cola.put_nowait(("osc", valor))
        print(f"OSC recibido: {etiqueta} -> {valor}.", flush=True)

    osc_dispatcher.map("/lampara", recibir)
    for address in valores_por_ruta:
        osc_dispatcher.map(address, recibir)
    return osc_dispatcher


async def escuchar_teclas(cola):
    """Lee las teclas numéricas locales y encola sus comandos.

    Parámetros:
        cola: asyncio.Queue compartida con el servidor OSC y el bucle principal.

    Devuelve:
        None.
    """
    while True:
        tecla = await leer_tecla()
        if tecla.lower() == "q" or not tecla:
            cola.put_nowait(None)
            return
        valor = valor_para_tecla(tecla)
        if valor is not None:
            cola.put_nowait(("teclado", valor))


async def leer_tecla():
    """Espera una tecla del terminal sin requerir que se pulse Enter.

    Parámetros:
        Ninguno.

    Devuelve:
        str: carácter leído, o una cadena vacía si se alcanza el fin de entrada.
    """
    loop = asyncio.get_running_loop()
    fd = sys.stdin.fileno()
    resultado = loop.create_future()

    def leer():
        """Lee un byte y completa el Future de la tecla.

        Parámetros:
            Ninguno.

        Devuelve:
            None.
        """
        if resultado.done():
            return
        try:
            tecla = os.read(fd, 1).decode("ascii", errors="ignore")
        except OSError as error:
            resultado.set_exception(error)
        else:
            resultado.set_result(tecla)

    loop.add_reader(fd, leer)
    try:
        return await resultado
    finally:
        loop.remove_reader(fd)


async def main():
    """Abre Zigbee, procesa las teclas y cierra los recursos al salir.

    Parámetros:
        Ninguno.

    Devuelve:
        int: código de salida (0 si termina normalmente, distinto de 0 si falla).
    """
    if not sys.stdin.isatty():
        print("Ejecuta lampara.py desde una terminal interactiva.", file=sys.stderr)
        return 2

    try:
        app = await ControllerApplication.new(hacer_config(), auto_form=False)
    except (OSError, zigpy.exceptions.ZigbeeException) as error:
        print(f"No se pudo abrir la red Zigbee o el dongle: {error}", file=sys.stderr)
        return 1

    try:
        device = buscar_lampara(app)
        if device is None:
            print(
                f"No se encontró ningún dispositivo con dirección NWK 0x{DIRECCION_NWK:04x}.",
                file=sys.stderr,
            )
            for known_device in app.devices.values():
                if known_device.ieee != app.state.node_info.ieee:
                    print(
                        f"  NWK=0x{int(known_device.nwk):04x} IEEE={known_device.ieee}",
                        file=sys.stderr,
                    )
            return 1

        cluster = buscar_cluster_onoff(device)
        if cluster is None:
            print(
                f"El dispositivo {device.ieee} no tiene cluster OnOff.",
                file=sys.stderr,
            )
            return 1

        settings = termios.tcgetattr(sys.stdin.fileno())
        osc_client = udp_client.SimpleUDPClient(OSC_HOST, OSC_PORT)
        cola = asyncio.Queue()
        loop = asyncio.get_running_loop()
        osc_protocol = osc_server.AsyncIOOSCUDPServer(
            (OSC_SERVER_HOST, OSC_SERVER_PORT),
            crear_dispatcher(cola),
            loop,
        )
        transport = None
        teclado_task = None
        try:
            tty.setcbreak(sys.stdin.fileno())
            try:
                transport, _ = await osc_protocol.create_serve_endpoint()
            except OSError as error:
                print(
                    f"No se pudo iniciar el servidor OSC en "
                    f"{OSC_SERVER_HOST}:{OSC_SERVER_PORT}: {error}",
                    file=sys.stderr,
                )
                return 1

            teclado_task = asyncio.create_task(escuchar_teclas(cola))
            print(
                f"Conectado a {device.ieee} (NWK=0x{DIRECCION_NWK:04x}). "
                f"OSC escucha en {OSC_SERVER_HOST}:{OSC_SERVER_PORT}. "
                "Teclas: 0 apaga, 1 enciende, 2 cambia estado, q sale. "
                "Por OSC, envía /lampara con 'a'/'s'/'d' o las rutas "
                "/lampara/ka, /lampara/ks y /lampara/kd con valor 1.",
                flush=True,
            )
            while True:
                comando = await cola.get()
                if comando is None:
                    break
                origen, valor = comando
                accion = accion_para_valor(valor)
                if accion is None:
                    continue

                if origen == "teclado":
                    try:
                        osc_client.send_message("/lampara", valor)
                    except OSError as error:
                        print(f"No se pudo enviar OSC /lampara: {error}", flush=True)
                    else:
                        print(f"OSC /lampara {valor} enviado.", flush=True)

                try:
                    await getattr(cluster, accion)()
                except (OSError, TimeoutError, zigpy.exceptions.ZigbeeException) as error:
                    print(f"Error al {accion}: {error}", flush=True)
                else:
                    print(f"{accion.upper()} enviado.", flush=True)
                    await leer_y_enviar_estado(cluster, osc_client)
        finally:
            if teclado_task is not None and not teclado_task.done():
                teclado_task.cancel()
                try:
                    await teclado_task
                except asyncio.CancelledError:
                    pass
            if transport is not None:
                transport.close()
            osc_client.close()
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, settings)
            print()
    finally:
        await app.shutdown()

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
