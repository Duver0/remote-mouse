"""Entrada de mouse, teclado y volumen en Windows."""
import ctypes
import sys
from ctypes import c_int32, c_size_t, c_uint16, c_uint32

MOVE, LDOWN, LUP, RDOWN, RUP, WHEEL = 0x1, 0x2, 0x4, 0x8, 0x10, 0x800
EXTENDED, KEYUP, UNICODE = 0x1, 0x2, 0x4

VK = {
    "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "esc": 0x1B, "tab": 0x09,
    "enter": 0x0D, "backspace": 0x08, "space": 0x20, "delete": 0x2E, "home": 0x24,
    "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26,
    "right": 0x27, "down": 0x28,
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
    **{c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"},
}
EXTENDED_KEYS = {"win", "delete", "home", "end", "pageup", "pagedown",
                 "left", "up", "right", "down"}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", c_int32), ("dy", c_int32), ("mouseData", c_uint32),
                ("dwFlags", c_uint32), ("time", c_uint32), ("extra", c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", c_uint16), ("wScan", c_uint16), ("dwFlags", c_uint32),
                ("time", c_uint32), ("extra", c_size_t)]


class _UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", c_uint32), ("u", _UNION)]


class Backend:
    def __init__(self):
        self._endpoint = None

    def init_thread(self):
        """COM debe inicializarse en el hilo que controla el volumen."""
        import comtypes
        comtypes.CoInitialize()

    def _send(self, *inputs):
        array = (INPUT * len(inputs))(*inputs)
        ctypes.windll.user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))

    def _mouse(self, flags, dx=0, dy=0, data=0):
        item = INPUT(type=0)
        item.mi = MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
        self._send(item)

    def _key(self, vk=0, scan=0, flags=0):
        item = INPUT(type=1)
        item.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
        return item

    def move(self, dx, dy):
        self._mouse(MOVE, dx, dy)

    def button(self, button, down):
        flags = {"left": (LDOWN, LUP), "right": (RDOWN, RUP)}[button]
        self._mouse(flags[0 if down else 1])

    def scroll(self, delta):
        self._mouse(WHEEL, data=delta)

    def text(self, value):
        data = value.replace("\r", "").encode("utf-16-le")
        for i in range(0, len(data), 2):
            unit = int.from_bytes(data[i:i + 2], "little")
            if unit == 10:
                self.combo(["enter"])
            else:
                self._send(self._key(scan=unit, flags=UNICODE),
                           self._key(scan=unit, flags=UNICODE | KEYUP))

    def combo(self, keys):
        if sorted(keys) == ["l", "win"]:
            ctypes.windll.user32.LockWorkStation()
            return
        ext = lambda k: EXTENDED if k in EXTENDED_KEYS else 0
        self._send(*[self._key(VK[k], flags=ext(k)) for k in keys],
                   *[self._key(VK[k], flags=ext(k) | KEYUP) for k in reversed(keys)])

    def _volume(self):
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        # Se consulta cada vez: el dispositivo de salida puede cambiar.
        device = AudioUtilities.GetSpeakers()
        if hasattr(device, "EndpointVolume"):  # pycaw reciente
            return device.EndpointVolume
        from comtypes import CLSCTX_ALL
        interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return interface.QueryInterface(IAudioEndpointVolume)

    def get_volume(self):
        v = self._volume()
        return v.GetMasterVolumeLevelScalar(), bool(v.GetMute())

    def set_volume(self, level):
        self._volume().SetMasterVolumeLevelScalar(level, None)

    def toggle_mute(self):
        v = self._volume()
        v.SetMute(not v.GetMute(), None)


class FakeBackend:
    """Para pruebas fuera de Windows: registra las llamadas."""
    def __init__(self):
        self.calls, self.level, self.muted = [], 0.5, False

    def init_thread(self): pass
    def move(self, dx, dy): self.calls.append(("move", dx, dy))
    def button(self, b, down): self.calls.append(("button", b, down))
    def scroll(self, d): self.calls.append(("scroll", d))
    def text(self, v): self.calls.append(("text", v))
    def combo(self, k): self.calls.append(("combo", k))
    def get_volume(self): return self.level, self.muted
    def set_volume(self, level): self.level = level
    def toggle_mute(self): self.muted = not self.muted


def create_backend():
    return Backend() if sys.platform == "win32" else FakeBackend()
