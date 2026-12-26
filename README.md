# Remote Mouse

**[⬇ Descargar RemoteMouse.exe para Windows](https://github.com/Duver0/remote-mouse/releases/latest/download/RemoteMouse.exe)** · [Ver todas las versiones](https://github.com/Duver0/remote-mouse/releases)

Controla un PC con Windows desde el navegador del celular, en la misma red Wi-Fi. En el celular no se instala nada: se escanea un QR y listo.

| Mouse | Teclado |
|---|---|
| <img src="docs/vista-mouse.png" width="260" alt="Vista de mouse"> | <img src="docs/vista-teclado.png" width="260" alt="Vista de teclado"> |

> **Estado:** MVP. El `.exe` se compila y arranca en Windows de forma automática; el mouse, el teclado y el volumen aún requieren prueba en un PC real.

## Características
- Emparejamiento por QR y reconexión sin volver a escanear.
- Touchpad con gestos, botones de clic y barra de scroll.
- Teclado del celular más modificadoras, atajos de Windows y F1-F12.
- Volumen y silencio del PC desde la barra superior.
- Ventana de escritorio con QR que queda en la bandeja.

## Instalación (PC con Windows 10 u 11)
1. Descarga [RemoteMouse.exe](https://github.com/Duver0/remote-mouse/releases/latest/download/RemoteMouse.exe) y déjalo en una carpeta fija.
2. Ábrelo. No necesita Python.
3. Si Windows SmartScreen avisa (el archivo no está firmado): **Más información → Ejecutar de todas formas**.
4. En el aviso del firewall, permite **redes privadas** (tu Wi-Fi debe estar marcada como privada).
5. Escanea el QR con el celular, en la misma red.

Queda en la bandeja y arranca con Windows. Se puede desactivar con la casilla **Iniciar con Windows**. Abrir el `.exe` otra vez muestra el QR.

## Acceso directo en el celular
- **iPhone (Safari):** Compartir → Agregar a inicio. Se abre como app.
- **Android (Chrome):** toca **Poner icono en el celular** y sigue los pasos (menú ⋮ → Agregar a pantalla principal). El icono abre en Chrome; el botón ⛶ activa la pantalla completa. La instalación como PWA real requiere HTTPS.

El acceso guarda la IP y la llave de tu PC. Reserva la IP en el router para que no cambie.

## App instalable en Android
La web también se publica en https://duver0.github.io/remote-mouse/ (GitHub Pages; requiere que el repositorio sea público y **Settings → Pages → Source: GitHub Actions**).

1. Escanea el QR del PC como siempre.
2. Toca **📲 Instalar app**: se abre la versión HTTPS, ya vinculada.
3. Toca **📲 Instalar app** otra vez y acepta.
4. Permite el acceso a la **red local** cuando Chrome lo pida.

La conexión con el PC sigue siendo directa por tu red. La llave se guarda solo en el celular. Si cambia la IP del PC, repite los pasos. Safari bloquea esta conexión, así que en iPhone se usa la versión local.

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
| "No se pudo iniciar" | Otro programa usa el puerto 8765 |
| No responde en una ventana | Se ejecuta como administrador y ignora la entrada |

## Limitaciones
- Los botones físicos de volumen del celular no se pueden usar desde una web.
- Ctrl+Alt+Supr no se puede simular.

## Desarrollo
Requiere Python 3.10 o superior. `iniciar.bat` ejecuta desde el código y `crear_exe.bat` compila. Cada push a `main` publica un `.exe` nuevo con GitHub Actions.

```bash
pip install -r requirements.txt
python tests/test_server.py
```
Fuera de Windows se usa `FakeBackend`, que solo registra las llamadas.

## Pendiente
- Probar en Windows.
- Lista de varios PCs guardados.
