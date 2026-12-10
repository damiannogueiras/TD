#!/usr/bin/env python3
"""Control the ZHA switch_hall entity and list registered ZHA devices."""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from dotenv import load_dotenv


ENTITY_ID = "light.switch_hall"
TIMEOUT_SECONDS = 10

load_dotenv(Path(__file__).with_name(".env"))


def api_request(base_url, token, path, method="GET", payload=None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        f"{base_url.rstrip('/')}{path}",
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        response_body = response.read()
    return json.loads(response_body) if response_body else None


def zha_ieee_address(device):
    for identifier in device.get("identifiers", []):
        if (
            isinstance(identifier, list)
            and len(identifier) == 2
            and identifier[0] == "zha"
        ):
            return identifier[1]
    return None


async def fetch_zha_devices(base_url, token):
    try:
        import websockets
    except ImportError as error:
        raise RuntimeError(
            "Falta la dependencia websockets. Instálala con "
            "'python3 -m pip install -r requirements.txt'."
        ) from error

    parsed_url = urlsplit(base_url)
    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        raise RuntimeError("HA_URL debe ser una URL http:// o https:// válida.")
    websocket_scheme = "wss" if parsed_url.scheme == "https" else "ws"
    websocket_url = urlunsplit(
        (
            websocket_scheme,
            parsed_url.netloc,
            f"{parsed_url.path.rstrip('/')}/api/websocket",
            "",
            "",
        )
    )

    try:
        async with websockets.connect(
            websocket_url, open_timeout=TIMEOUT_SECONDS
        ) as connection:
            greeting = json.loads(await connection.recv())
            if greeting.get("type") != "auth_required":
                raise RuntimeError("Home Assistant no inició la autenticación WebSocket.")

            await connection.send(
                json.dumps({"type": "auth", "access_token": token})
            )
            authentication = json.loads(await connection.recv())
            if authentication.get("type") != "auth_ok":
                raise RuntimeError("Home Assistant rechazó el token de acceso.")

            await connection.send(
                json.dumps({"id": 1, "type": "config/device_registry/list"})
            )
            response = json.loads(await connection.recv())
    except websockets.exceptions.WebSocketException as error:
        raise RuntimeError(f"Error en la conexión WebSocket: {error}") from error

    if response.get("id") != 1 or not response.get("success"):
        detail = response.get("error", {}).get("message", "respuesta no válida")
        raise RuntimeError(f"Home Assistant no pudo listar los dispositivos: {detail}")

    return [
        (device, zha_ieee_address(device))
        for device in response.get("result", [])
        if zha_ieee_address(device) is not None
    ]


def main():
    parser = argparse.ArgumentParser(
        description="Controla el interruptor o lista dispositivos Zigbee de Home Assistant."
    )
    parser.add_argument(
        "accion",
        choices=("on", "off", "devices"),
        help="on/off controla el interruptor; devices lista los dispositivos ZHA",
    )
    args = parser.parse_args()

    base_url = os.environ.get("HA_URL", "http://192.168.1.36:8123")
    token = os.environ.get("HA_TOKEN")
    if not token:
        print("Falta HA_TOKEN. Define un token de acceso de Home Assistant.", file=sys.stderr)
        return 2

    if args.accion == "devices":
        try:
            devices = asyncio.run(fetch_zha_devices(base_url, token))
        except (OSError, TimeoutError, RuntimeError) as error:
            print(f"No se pudieron obtener los dispositivos Zigbee: {error}", file=sys.stderr)
            return 1
        if not devices:
            print("No hay dispositivos Zigbee registrados en ZHA.")
            return 0
        for device, ieee_address in sorted(
            devices,
            key=lambda item: item[0].get("name_by_user")
            or item[0].get("name")
            or "",
        ):
            name = device.get("name_by_user") or device.get("name") or "Sin nombre"
            print(
                f"ID de Home Assistant: {device.get('id', 'desconocido')} | "
                f"IEEE: {ieee_address} | Nombre: {name}"
            )
        return 0

    service = "turn_on" if args.accion == "on" else "turn_off"
    entity_path = quote(ENTITY_ID, safe="")

    try:
        api_request(base_url, token, f"/api/states/{entity_path}")
        api_request(
            base_url,
            token,
            f"/api/services/light/{service}",
            method="POST",
            payload={"entity_id": ENTITY_ID},
        )
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace").strip()
        if error.code == 404:
            detail = f"La entidad {ENTITY_ID} no existe o no está disponible."
        print(f"Error de Home Assistant (HTTP {error.code}): {detail}", file=sys.stderr)
        return 1
    except (URLError, TimeoutError) as error:
        print(f"No se pudo conectar con Home Assistant en {base_url}: {error}", file=sys.stderr)
        return 1

    print(f"Acción '{service}' enviada a {ENTITY_ID}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())