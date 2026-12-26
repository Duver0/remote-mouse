"""Ventana de escritorio: muestra el QR y queda en la bandeja al cerrarse."""
import ctypes
import json
import logging
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from urllib.request import ProxyHandler, build_opener
from pathlib import Path

import qrcode
from PIL import Image, ImageTk

from server import DATA_FILE, PORT, Pairing, Server
from winput import create_backend


SETTINGS = DATA_FILE.parent / "settings.json"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" "{Path(__file__).resolve()}" --tray'


def set_autostart(enabled):
    """Guarda la preferencia y la aplica en el registro del usuario actual."""
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps({"autostart": enabled}))
    if sys.platform != "win32":
        return
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, "RemoteMouse", 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(key, "RemoteMouse")
            except FileNotFoundError:
                pass


def autostart_enabled():
    try:
        return bool(json.loads(SETTINGS.read_text())["autostart"])
    except (OSError, ValueError, KeyError, TypeError):
        return True  # activado desde la primera apertura


def show_running_instance():
    try:
        with build_opener(ProxyHandler({})).open(f"http://127.0.0.1:{PORT}/show", timeout=3) as r:
            return r.read() == b"ok"
    except OSError:
        return False


ICON_DIR = Path(__file__).parent


def tray_image():
    return Image.open(ICON_DIR / "web" / "icon.png")


def main():
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        # La barra de tareas agrupa la ventana con su propio icono, no con el de Python.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Duver0.RemoteMouse")
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=DATA_FILE.parent / "log.txt", filemode="w", level=logging.WARNING)
    root = tk.Tk()
    root.withdraw()
    if sys.platform == "win32":
        root.iconbitmap(default=str(ICON_DIR / "icon.ico"))  # ventana y diálogos
    root.title("Remote Mouse")
    root.resizable(False, False)

    server = Server(create_backend(), Pairing())
    try:
        server.start_in_thread()
    except OSError as error:
        if not show_running_instance():
            messagebox.showerror("Remote Mouse", f"No se pudo iniciar: el puerto {PORT} está ocupado.\n{error}")
        return

    autostart = tk.BooleanVar(value=autostart_enabled())

    def apply_autostart():
        try:
            set_autostart(autostart.get())  # también actualiza la ruta si moviste el .exe
        except OSError:
            logging.exception("No se pudo configurar el inicio automático")

    apply_autostart()

    tk.Label(root, text="Escanea con la cámara del celular", font=("Segoe UI", 12)).pack(padx=24, pady=(16, 8))
    qr_label = tk.Label(root)
    qr_label.pack(padx=24)
    url_label = tk.Label(root, font=("Segoe UI", 9), fg="#555")
    url_label.pack(pady=4)
    status = tk.Label(root, font=("Segoe UI", 11))
    status.pack(pady=4)

    def unpair():
        if messagebox.askyesno("Desvincular", "¿Desvincular todos los celulares?"):
            server.revoke_all()

    tk.Checkbutton(root, text="Iniciar con Windows", variable=autostart,
                   command=apply_autostart).pack()
    tk.Button(root, text="Desvincular", command=unpair).pack(pady=(4, 16))

    def show_window():
        root.deiconify()
        root.lift()
        root.focus_force()

    shown = None

    def refresh():
        nonlocal shown
        if server.pairing.expired():
            server.pairing.new_code()
        url = server.url()
        if url != shown:
            shown = url
            image = qrcode.make(url, box_size=7, border=2).get_image().convert("RGB")
            qr_label.image = ImageTk.PhotoImage(image)
            qr_label.config(image=qr_label.image)
            url_label.config(text=url.split("#")[0])
        count = len(server.clients)
        status.config(text=f"● Conectados: {count}" if count else "○ Esperando conexión",
                      fg="#15803d" if count else "#666")
        root.after(1000, refresh)

    def watch_show():
        if server.show_requested.is_set():
            server.show_requested.clear()
            show_window()
        root.after(300, watch_show)

    refresh()
    watch_show()
    tray = False

    try:
        import pystray

        def show(*_):
            server.show_requested.set()

        def quit_app(*_):
            icon.stop()
            root.after(0, root.destroy)

        icon = pystray.Icon("RemoteMouse", tray_image(), "Remote Mouse", pystray.Menu(
            pystray.MenuItem("Mostrar QR", show, default=True),
            pystray.MenuItem("Salir", quit_app)))
        threading.Thread(target=icon.run, daemon=True).start()
        root.protocol("WM_DELETE_WINDOW", root.withdraw)
        tray = True
    except Exception:
        logging.exception("Sin bandeja: cerrar la ventana termina el programa")

    # Al arrancar con Windows queda oculto, salvo que no haya ningún celular vinculado.
    if not (tray and "--tray" in sys.argv and server.pairing.devices):
        show_window()

    root.mainloop()


if __name__ == "__main__":
    main()
