"""Ventana de escritorio: muestra el QR y queda en la bandeja al cerrarse."""
import ctypes
import sys
import threading
import tkinter as tk
from tkinter import messagebox

import qrcode
from PIL import Image, ImageDraw, ImageTk

from server import Pairing, Server
from winput import create_backend


def tray_image():
    image = Image.new("RGB", (64, 64), "#2563eb")
    ImageDraw.Draw(image).rounded_rectangle((18, 8, 46, 56), radius=14, fill="white")
    return image


def main():
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    root = tk.Tk()
    root.title("Remote Mouse")
    root.resizable(False, False)

    server = Server(create_backend(), Pairing())
    try:
        server.start_in_thread()
    except OSError as error:
        root.withdraw()
        messagebox.showerror("Remote Mouse", f"No se pudo iniciar (¿ya está abierto?).\n{error}")
        return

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

    tk.Button(root, text="Desvincular", command=unpair).pack(pady=(4, 16))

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

    refresh()

    try:
        import pystray

        def show(*_):
            root.after(0, root.deiconify)

        def quit_app(*_):
            icon.stop()
            root.after(0, root.destroy)

        icon = pystray.Icon("RemoteMouse", tray_image(), "Remote Mouse", pystray.Menu(
            pystray.MenuItem("Mostrar QR", show, default=True),
            pystray.MenuItem("Salir", quit_app)))
        threading.Thread(target=icon.run, daemon=True).start()
        root.protocol("WM_DELETE_WINDOW", root.withdraw)
    except Exception:
        pass  # sin bandeja: cerrar la ventana termina el programa

    root.mainloop()


if __name__ == "__main__":
    main()
