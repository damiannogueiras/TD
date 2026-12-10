# Proyectos Touch Designer

---

### Configuración

Necesitamos nuestro propio virtual environment para poder usar las librerias que no trae por defecto TD

> Instalar Versión Python 3.11, ya que es la que utiliza TD

Crear _virtual environment_ con `python3 -m venv venvTD311`

Activarlo con `source venvTD/bin/activate`

Ya podemos instalar las librerias que necesitemos con `pip install <libreria>`

También utilizando `pip install -r requirements.txt`

### Librerias

> [!CAUTION]
> Otras versiones pueden dar problemas

- mediapipe==0.10.14
- python-osc==1.8.0

### Control de TouchDesigner con MCP

Este repo incluye el componente `mcp_webserver_base.tox` (importado en `/project1`), que expone un **servidor API** de TouchDesigner para que agentes de IA lo controlen mediante el **Model Context Protocol (MCP)**.

- Repositorio: [github.com/8beeeaaat/touchdesigner-mcp](https://github.com/8beeeaaat/touchdesigner-mcp)
- Guía de instalación: [docs/installation.md](https://github.com/8beeeaaat/touchdesigner-mcp/blob/main/docs/installation.md)
- Última release: [releases/latest](https://github.com/8beeeaaat/touchdesigner-mcp/releases/latest)
- Versiones usadas aquí: MCP server `2.0.0` / API server `1.5.0` (compatibles entre sí)

El servidor corre en el puerto `9981` (webserverDAT `mpc_webserver`). Para que el agente se conecte, el proyecto debe estar abierto en TouchDesigner con el componente activo.

### Ejemplos

#### [MediaPipe con Particulas](./proyectos/samples/mp_Particle/)

<img float="left" style="margin-right:20px" height="100" src="proyectos/samples/mp_Particle/img/out1.gif"></img>

#### [MediaPipe con Feedback](./proyectos/samples/mp_Pop/)

<img float="left" style="margin-right:20px" height="100" src="proyectos/samples/mp_Pop/pop.gif"></img>


---

