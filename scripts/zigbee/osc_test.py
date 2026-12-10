#!/usr/bin/env python3
"""Muestra todos los mensajes OSC recibidos por UDP en localhost:7001."""

from pythonosc import dispatcher, osc_server


HOST = "127.0.0.1"
PORT = 7001


def imprimir_mensaje(remitente, direccion, *valores):
    """Imprime el origen, la dirección OSC y todos sus argumentos.

    Parámetros:
        remitente: tupla con la IP y el puerto de origen.
        direccion: dirección/canal OSC del mensaje.
        *valores: argumentos OSC recibidos.

    Devuelve:
        None.
    """
    ip, puerto = remitente
    print(
        f"Desde {ip}:{puerto} | Canal: {direccion} | Valores: {valores}",
        flush=True,
    )


def main():
    """Inicia el servidor OSC hasta que se interrumpa con Ctrl+C.

    Parámetros:
        Ninguno.

    Devuelve:
        None.
    """
    osc_dispatcher = dispatcher.Dispatcher()
    osc_dispatcher.set_default_handler(
        imprimir_mensaje,
        needs_reply_address=True,
    )
    servidor = osc_server.BlockingOSCUDPServer((HOST, PORT), osc_dispatcher)
    print(f"Escuchando OSC por UDP en {HOST}:{PORT}. Ctrl+C para salir.", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor OSC detenido.", flush=True)
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()