"""Servidor LAN: sirve la web, empareja dispositivos y recibe comandos."""
import asyncio
import hashlib
import json
import logging
import math
import os
import secrets
import socket
import threading
import time
from pathlib import Path

from aiohttp import WSMsgType, web

from winput import VK

PORT = 8765
PAIR_TTL = 300
HOSTED_ORIGIN = "https://duver0.github.io"  # la app instalada desde GitHub Pages
WEB_DIR = Path(__file__).parent / "web"
DATA_FILE = Path(os.getenv("APPDATA", Path.home())) / "RemoteMouse" / "devices.json"


def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))  # no envía datos
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Pairing:
    def __init__(self, path=DATA_FILE):
        self.path = Path(path)
        try:
            self.devices = set(json.loads(self.path.read_text()))
        except (OSError, ValueError, TypeError):
            self.devices = set()
        self.new_code()

    def new_code(self):
        self.code = secrets.token_urlsafe(16)
        self.expires = time.monotonic() + PAIR_TTL

    def expired(self):
        return time.monotonic() > self.expires

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(sorted(self.devices)))

    def redeem(self, code):
        """Canjea el código del QR (un solo uso) por un token permanente."""
        if self.expired() or not secrets.compare_digest(code.encode(), self.code.encode()):
            return None
        token = secrets.token_urlsafe(32)
        self.devices.add(digest(token))
        self._save()
        self.new_code()
        return token

    def valid(self, token):
        return digest(token) in self.devices

    def revoke_all(self):
        self.devices.clear()
        self._save()
        self.new_code()


def number(value, low, high):
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("número inválido")
    return max(low, min(high, value))


class Server:
    def __init__(self, backend, pairing, host="0.0.0.0", port=PORT):
        self.backend, self.pairing = backend, pairing
        self.host, self.port = host, port
        self.clients = set()
        self.show_requested = threading.Event()
        self.loop = None
        self.error = None

    def url(self):
        return f"http://{lan_ip()}:{self.port}/#pair={self.pairing.code}"

    def app(self):
        app = web.Application()
        app.router.add_get("/", self.index)
        app.router.add_get("/ws", self.socket)
        app.router.add_get("/icon.png", self.icon)
        app.router.add_get("/icon-square.png", self.icon)
        app.router.add_get("/show", self.show)
        return app

    async def index(self, request):
        return web.FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    async def icon(self, request):
        return web.FileResponse(WEB_DIR / request.path.lstrip("/"))

    async def show(self, request):
        """Una segunda apertura del programa pide mostrar la ventana."""
        if request.remote not in ("127.0.0.1", "::1"):
            raise web.HTTPForbidden()
        self.show_requested.set()
        return web.Response(text="ok")

    def state(self):
        try:
            level, muted = self.backend.get_volume()
        except Exception:  # sin dispositivo de audio; COMError no es OSError
            logging.exception("No se pudo leer el volumen")
            level, muted = 0.5, False
        return {"t": "state", "volume": level, "muted": muted, "name": socket.gethostname()}

    async def socket(self, request):
        origin = request.headers.get("Origin")
        if origin and origin not in (f"http://{request.host}", HOSTED_ORIGIN):
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=8192)
        await ws.prepare(request)
        if not await self.authenticate(ws):
            await ws.close(code=4001)
            return ws
        self.clients.add(ws)
        held = set()
        try:
            await self.send_state(ws)
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    data = json.loads(msg.data)
                    self.handle(data, held)
                    if data["t"] in ("volume", "mute"):
                        await self.send_state(ws)
                except (ValueError, KeyError, TypeError, AttributeError):
                    logging.warning("Mensaje ignorado")
                except Exception:
                    logging.exception("Error de Windows")
        finally:
            for button in held:  # evita botones pegados si se corta la red
                self.backend.button(button, False)
            self.clients.discard(ws)
        return ws

    async def authenticate(self, ws):
        try:
            data = await ws.receive_json(timeout=10)
            if "pair" in data:
                token = self.pairing.redeem(str(data["pair"]))
                if token:
                    await ws.send_json({"t": "paired", "token": token})
                return token is not None
            return self.pairing.valid(str(data["token"]))
        except (ValueError, KeyError, TypeError, asyncio.TimeoutError):
            return False

    async def send_state(self, ws):
        await ws.send_json(self.state())

    def handle(self, data, held):
        kind = data["t"]
        if kind == "move":
            self.backend.move(round(number(data["dx"], -2000, 2000)),
                              round(number(data["dy"], -2000, 2000)))
        elif kind == "button":
            button, down = data["b"], data["down"] is True
            if button not in ("left", "right"):
                raise ValueError("botón")
            (held.add if down else held.discard)(button)
            self.backend.button(button, down)
        elif kind == "scroll":
            self.backend.scroll(round(number(data["dy"], -1200, 1200)))
        elif kind == "text":
            if not isinstance(data["v"], str) or len(data["v"]) > 1000:
                raise ValueError("texto")
            self.backend.text(data["v"])
        elif kind == "combo":
            keys = data["keys"]
            if not isinstance(keys, list) or not 0 < len(keys) <= 5 or any(k not in VK for k in keys):
                raise ValueError("teclas")
            self.backend.combo(keys)
        elif kind == "volume":
            self.backend.set_volume(number(data["level"], 0.0, 1.0))
        elif kind == "mute":
            self.backend.toggle_mute()
        else:
            raise ValueError("tipo")

    async def _revoke(self):
        self.pairing.revoke_all()
        for ws in list(self.clients):
            await ws.close(code=4001)

    def revoke_all(self):
        asyncio.run_coroutine_threadsafe(self._revoke(), self.loop)

    def start_in_thread(self):
        ready = threading.Event()

        async def start():
            runner = web.AppRunner(self.app(), access_log=None)
            await runner.setup()
            await web.TCPSite(runner, self.host, self.port).start()

        def run():
            self.loop = asyncio.new_event_loop()
            try:
                self.backend.init_thread()
                self.loop.run_until_complete(start())
            except Exception as error:
                self.error = error
                ready.set()
                return
            ready.set()
            self.loop.run_forever()

        threading.Thread(target=run, daemon=True).start()
        ready.wait()
        if self.error:
            raise self.error
