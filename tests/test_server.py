import asyncio
import ctypes
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from aiohttp.test_utils import TestClient, TestServer

from server import Pairing, Server
from winput import INPUT, FakeBackend


async def main():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "devices.json"
        backend, pairing = FakeBackend(), Pairing(path)
        server = Server(backend, pairing)
        async with TestClient(TestServer(server.app())) as client:
            assert (await client.get("/")).status == 200
            assert (await client.get("/icon.png")).status == 200
            assert (await client.get("/show")).status == 200 and server.show_requested.is_set()

            assert (await client.get("/icon-square.png")).status == 200
            headers = {"Upgrade": "websocket", "Connection": "Upgrade", "Origin": "https://otro.example"}
            assert (await client.get("/ws", headers=headers)).status == 403
            ok = await client.ws_connect("/ws", origin="https://duver0.github.io")
            await ok.close()

            bad = await client.ws_connect("/ws")
            await bad.send_json({"token": "falso"})
            await bad.receive()
            assert bad.close_code == 4001

            code = pairing.code
            ws = await client.ws_connect("/ws")
            await ws.send_json({"pair": code})
            token = (await ws.receive_json())["token"]
            assert (await ws.receive_json())["t"] == "state"
            assert pairing.redeem(code) is None, "el código debe ser de un solo uso"
            assert Pairing(path).valid(token), "el token debe persistir"

            for msg in [{"t": "move", "dx": 9999, "dy": -3}, {"t": "combo", "keys": ["cmd"]},
                        {"t": "move", "dx": "x", "dy": 0}, [1], {"t": "text", "v": "hola ñ"},
                        {"t": "combo", "keys": ["win", "d"]}, {"t": "button", "b": "left", "down": True}]:
                await ws.send_json(msg)
            await ws.send_str("basura")
            await ws.send_json({"t": "volume", "level": 5})
            assert (await ws.receive_json())["volume"] == 1.0
            await ws.close()
            await asyncio.sleep(0.1)
            assert backend.calls == [("move", 2000, -3), ("text", "hola ñ"), ("combo", ["win", "d"]),
                                     ("button", "left", True), ("button", "left", False)], backend.calls

            again = await client.ws_connect("/ws")
            await again.send_json({"token": token})
            assert (await again.receive_json())["t"] == "state"
            server.loop = asyncio.get_running_loop()
            server.revoke_all()
            await again.receive()
            assert again.close_code == 4001 and not pairing.valid(token)

    if ctypes.sizeof(ctypes.c_void_p) == 8:
        assert ctypes.sizeof(INPUT) == 40, "tamaño de INPUT incorrecto"
    print("OK")


asyncio.run(main())
