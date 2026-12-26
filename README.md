# Remote Mouse

Controla un PC con Windows desde el navegador del celular, en la misma red Wi-Fi. En el celular no se instala nada: se escanea un QR y listo.

| Mouse | Teclado |
|---|---|
| <img src="docs/vista-mouse.png" width="260" alt="Vista de mouse"> | <img src="docs/vista-teclado.png" width="260" alt="Vista de teclado"> |

> **Estado:** primera versión (MVP). El servidor y la web se probaron en Linux con la entrada simulada. La ventana, la bandeja, el volumen, el envío de teclas y el `.exe` aún no se han probado en Windows.

## Características
- Emparejamiento por QR y reconexión sin volver a escanear.
- Touchpad con gestos, botones de clic y barra de scroll.
- Teclado del celular más modificadoras, atajos de Windows y F1-F12.
- Volumen y silencio del PC desde la barra superior.
- Ventana de escritorio con QR que queda en la bandeja.

## Requisitos
- Windows 10 u 11.
- Python 3.10 o superior, con el lanzador `py`.
- PC y celular en la misma red.

## Instalación y uso
1. Clona el repositorio: `git clone https://github.com/Duver0/remote-mouse.git`
2. Ejecuta `iniciar.bat`. Crea el entorno virtual, instala las dependencias y abre la ventana.
3. Si el firewall de Windows pregunta, permite solo **redes privadas**.
4. Escanea el QR con la cámara del celular (el código dura 5 minutos y sirve una vez).
5. En el navegador, usa **Agregar a pantalla de inicio**. Ese acceso es tu PC guardado.

Para generar un ejecutable: `crear_exe.bat` crea `dist\RemoteMouse.exe`.

## Controles
| Acción | Cómo |
|---|---|
| Mover el cursor | Un dedo sobre el touchpad |
| Clic izquierdo | Un toque o el botón izquierdo |
| Clic derecho | Toque con dos dedos o el botón derecho |
| Scroll | Barra derecha o dos dedos |
| Arrastrar | Mantener presionado y mover |
| Combinaciones | Tocar Ctrl, Alt, Shift o Win y luego la tecla |
| Menú Inicio | Tocar Win dos veces |

En la barra derecha, bajar el dedo baja la página. Con dos dedos el contenido sigue al dedo.

## Cómo funciona
```
Celular (navegador) --HTTP + WebSocket, red local--> Agente (Python) --> Windows
```

| Archivo | Responsabilidad |
|---|---|
| `app.py` | Ventana con QR e ícono en la bandeja |
| `server.py` | Servidor aiohttp, emparejamiento y validación de mensajes |
| `winput.py` | Mouse y teclado con `SendInput`, volumen con `pycaw` |
| `web/index.html` | Interfaz del celular, sin compilación |
| `tests/test_server.py` | Pruebas del servidor con entrada simulada |

El servidor escucha en el puerto **8765**.

### Protocolo (JSON por WebSocket en `/ws`)
El primer mensaje autentica: `{"pair":"código"}` o `{"token":"..."}`.

| Mensaje | Efecto |
|---|---|
| `{"t":"move","dx":4,"dy":-2}` | Mueve el cursor |
| `{"t":"button","b":"left","down":true}` | Presiona o suelta un botón |
| `{"t":"scroll","dy":-120}` | Scroll vertical |
| `{"t":"text","v":"hola"}` | Escribe texto |
| `{"t":"combo","keys":["win","d"]}` | Envía una combinación |
| `{"t":"volume","level":0.6}` | Ajusta el volumen (0 a 1) |
| `{"t":"mute"}` | Alterna el silencio |

El servidor responde con `paired` (token) y `state` (volumen, silencio y nombre del PC). Si la autenticación falla, cierra con el código `4001`.

## Seguridad
- El código del QR es de un solo uso y expira.
- En el PC solo se guarda el hash de cada token, en `%APPDATA%\RemoteMouse\devices.json`.
- Solo se aceptan los mensajes de la tabla; no hay ejecución de comandos arbitrarios. Aun así, un celular emparejado controla el PC por completo.
- **El tráfico es HTTP sin cifrar.** Úsalo solo en redes de confianza y no escribas contraseñas.
- El acceso guardado en el celular contiene la llave: no lo compartas.
- **Desvincular** revoca todos los celulares.

## Solución de problemas
| Problema | Qué revisar |
|---|---|
| El celular no carga la página | Misma red, firewall en red privada y que la red no aísle clientes (común en redes de invitados) |
| El QR muestra una IP rara | Desactiva la VPN o los adaptadores virtuales |
| Dejó de reconectar | La IP del PC cambió: escanea de nuevo y reserva la IP en el router |
| "No se pudo iniciar" | Ya hay una instancia abierta o el puerto 8765 está ocupado |
| No responde en una ventana | Se ejecuta como administrador y ignora la entrada |

## Limitaciones
- Los botones físicos de volumen del celular no se pueden usar desde una web.
- Ctrl+Alt+Supr no se puede simular.

## Desarrollo
```bash
pip install -r requirements.txt
python tests/test_server.py
```
Fuera de Windows se usa `FakeBackend`, que solo registra las llamadas.

## Pendiente
- Probar en Windows.
- Lista de varios PCs guardados.
