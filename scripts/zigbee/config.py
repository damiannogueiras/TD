#!/usr/bin/env python3
"""Empareja y controla dispositivos Zigbee con el dongle Sonoff (EFR32 + zigpy).

Uso:
    python scripts/zigbee/config.py pair                     # abre la red 120 s
    python scripts/zigbee/config.py devices                  # lista dispositivos
    python scripts/zigbee/config.py on -d 0x1234              # enciende
    python scripts/zigbee/config.py off -d bombilla
    python scripts/zigbee/config.py toggle -d 0x1234
"""

import argparse
import asyncio
import logging
import sys

import zigpy.config
import zigpy.exceptions
from bellows.zigbee.application import ControllerApplication

PUERTO = "/dev/cu.usbserial-3130"
BASE_DATOS = "zigbee.db"
CANAL = 15
CLUSTER_ONOFF = 0x0006


def hacer_config():
    # Sin CONFIG_SCHEMA: ControllerApplication ya valida el dict internamente
    # (validarlo dos veces rompe la configuración de proveedores OTA).
    return {
        zigpy.config.CONF_DEVICE: {
            zigpy.config.CONF_DEVICE_PATH: PUERTO,
        },
        zigpy.config.CONF_DATABASE: BASE_DATOS,
        zigpy.config.CONF_NWK: {
            zigpy.config.CONF_NWK_CHANNEL: CANAL,
        },
    }


def dispositivos(app):
    """Dispositivos de la red, sin contar el propio coordinador."""
    return [
        dev for dev in app.devices.values()
        if dev.ieee != app.state.node_info.ieee
    ]


def cluster_onoff(dev):
    """Devuelve el cluster OnOff del dispositivo, o None si no lo tiene."""
    for ep_id, ep in dev.endpoints.items():
        if ep_id == 0:  # endpoint ZDO, no tiene clusters ZCL
            continue
        cluster = getattr(ep, "in_clusters", {}).get(CLUSTER_ONOFF)
        if cluster is not None:
            return cluster
    return None


def mostrar(app):
    devs = dispositivos(app)
    if not devs:
        print("No hay dispositivos emparejados todavía.")
        return
    print(f"{len(devs)} dispositivo(s) en la red:")
    for dev in devs:
        marca = f"{dev.manufacturer or '?'} {dev.model or '?'}".strip()
        print(
            f"  {dev.ieee}  NWK=0x{dev.nwk:04x}  {marca}"
            f"  [{'on/off' if cluster_onoff(dev) else 'sin on/off'}]"
        )


def buscar(app, texto):
    """Busca un dispositivo por IEEE, dirección NWK, fabricante o modelo."""
    devs = dispositivos(app)
    if not texto:
        if len(devs) == 1:
            return devs[0], None
        return None, (
            "Indica qué dispositivo con --dispositivo (IEEE, NWK, marca o modelo)."
        )

    q = texto.lower().replace(":", "").replace("0x", "")
    encontrados = []
    for dev in devs:
        campos = (
            str(dev.ieee).lower(),
            str(dev.ieee).lower().replace(":", ""),
            f"{dev.nwk:04x}",
            (dev.manufacturer or "").lower(),
            (dev.model or "").lower(),
        )
        if any(q in campo for campo in campos):
            encontrados.append(dev)

    if len(encontrados) == 1:
        return encontrados[0], None
    if not encontrados:
        return None, f"No hay ningún dispositivo que coincida con '{texto}'."
    return None, "Varios dispositivos coinciden: " + ", ".join(
        str(dev.ieee) for dev in encontrados
    )


class Eventos:
    """Imprime los eventos de unión para ver el progreso en tiempo real."""

    def device_joined(self, dev):
        print(
            f"→ Se ha unido {dev.ieee} (NWK=0x{dev.nwk:04x}); entrevistando...",
            flush=True,
        )

    def device_initialized(self, dev):
        print(
            f"✓ Listo: {dev.ieee} | {dev.manufacturer} | {dev.model}",
            flush=True,
        )


def parse_args():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "accion",
        nargs="?",
        default="pair",
        choices=("pair", "devices", "on", "off", "toggle"),
        help="pair (por defecto), devices, on, off o toggle",
    )
    parser.add_argument(
        "-d", "--dispositivo", help="IEEE, NWK (0x1234), fabricante o modelo"
    )
    parser.add_argument(
        "-t", "--segundos", type=int, default=120, help="ventana de emparejamiento"
    )
    parser.add_argument("--debug", action="store_true", help="logs de zigpy")
    args = parser.parse_args()
    if not 1 <= args.segundos <= 254:
        parser.error("--segundos debe estar entre 1 y 254")
    return args


async def main():
    args = parse_args()
    if args.debug:
        logging.basicConfig(level=logging.DEBUG)

    try:
        app = await ControllerApplication.new(
            hacer_config(), auto_form=(args.accion == "pair")
        )
    except zigpy.exceptions.NetworkNotFormed:
        print(
            "La red Zigbee no está formada. Ejecuta primero: "
            "python scripts/zigbee/config.py pair",
            file=sys.stderr,
        )
        return 1
    except (OSError, zigpy.exceptions.ZigbeeException) as error:
        print(f"No se pudo abrir el dongle en {PUERTO}: {error}", file=sys.stderr)
        return 1

    try:
        if args.accion == "pair":
            app.add_listener(Eventos())
            print(
                f"Red {CANAL} abierta {args.segundos} s. Pon el dispositivo en modo "
                "emparejamiento (reset 5-10 s). Ctrl+C para salir.",
                flush=True,
            )
            await app.permit(args.segundos)
            try:
                await asyncio.sleep(args.segundos)
            except asyncio.CancelledError:
                print("\nCerrando la red...")
                raise
            print()
            mostrar(app)

        elif args.accion == "devices":
            mostrar(app)

        else:  # on / off / toggle
            dev, error = buscar(app, args.dispositivo)
            if error:
                print(error, file=sys.stderr)
                mostrar(app)
                return 1

            cluster = cluster_onoff(dev)
            if cluster is None:
                print(
                    f"{dev.ieee} no expone el cluster OnOff (0x0006).",
                    file=sys.stderr,
                )
                return 1

            await getattr(cluster, args.accion)()
            # La lectura de estado hace otra consulta Zigbee y puede añadir latencia.
            # try:
            #     estado, _ = await cluster.read_attributes(
            #         ["on_off"], allow_cache=False
            #     )
            #     info = f" (estado={estado.get('on_off')})"
            # except Exception:
            #     info = ""
            print(
                f"{args.accion.upper()} enviado a {dev.ieee} "
                f"({dev.manufacturer} {dev.model})"
            )

    finally:
        await app.shutdown()

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
