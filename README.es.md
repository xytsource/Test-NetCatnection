# Test-NetCatnection

Herramienta de escritorio para Windows que permite comprobar la conectividad TCP de direcciones IP. Está orientada al diagnóstico de redes y al soporte CCTV.

**Versión 1.0.4 · Windows · Python y Tkinter · Licencia MIT**

[English](README.md)

[Descargar para Windows (x64)](https://github.com/xytsource/Test-NetCatnection/releases/latest)

En Assets, descarga el ZIP que termina en `windows-x64-release.zip`, extráelo y abre `Test-NetCatnection.exe`. No necesitas instalar Python.

![Vista previa de la interfaz](docs/interface.png)

## Funciones

- Prueba los puertos TCP 80, 8000, 443 y 554, con un quinto puerto opcional.
- Admite direcciones IPv4 e IPv6.
- Ejecuta las pruebas en paralelo y muestra sus resultados en un registro de actividad.
- No requiere credenciales ni SDK de Hikvision.
- Ventana compacta, redimensionable y con indicadores visuales de conexión.

## Uso

Para ejecutar desde el código, instala Python 3.12 con Tkinter y utiliza `Iniciar.bat`.

Ingresa la IP, elige el modo de conexión y pulsa **TEST**. El campo **EXTRA PORT** es opcional.

| Modo | Espera inicial | Reintento por timeout |
| --- | ---: | ---: |
| FAST | 3 s | No |
| NORMAL | 3 s | 6 s |
| SLOW LINK | 6 s | 15 s |

**OPEN** indica que se estableció una conexión TCP; no confirma que el servicio esté operativo ni autenticado. **CLOSED** indica rechazo explícito y **TIMEOUT** indica que no se recibió respuesta a tiempo.

Usa la herramienta únicamente en equipos que administras o tienes autorización para diagnosticar. No almacena el historial de IP en disco ni envía telemetría.

## Compilación

Ejecuta `Crear_EXE.bat` en Windows. El resultado se genera en `dist/Test-NetCatnection.exe`. Antes de publicar una versión, consulta [la lista de verificación](docs/RELEASING.md).

## Licencia

[MIT](LICENSE), sin perjuicio de las licencias de terceros que correspondan. [Avisos de terceros](THIRD_PARTY_NOTICES.md).

Mantenido por **XYTSOURCE**.
