use super::*;
use std::{fs, io::{Read, Write}, net::TcpStream, path::PathBuf, sync::{OnceLock, atomic::{AtomicIsize, AtomicU32, Ordering::SeqCst}}, time::Duration};
use windows::{Win32::{Foundation::*, Graphics::Gdi::*, System::{LibraryLoader::GetModuleHandleW, SystemInformation::*}, UI::{Controls::*, HiDpi::GetDpiForSystem, Shell::*, WindowsAndMessaging::*}}, core::*};
const RUN: &str = r"Software\Microsoft\Windows\CurrentVersion\Run";
const TRAY: u32 = WM_APP + 1; const SHOW: u32 = WM_APP + 2;
static WND: AtomicIsize = AtomicIsize::new(0);
static TASKBAR: AtomicU32 = AtomicU32::new(0);
static APP: OnceLock<Arc<App>> = OnceLock::new();
static QR: Mutex<(String, Vec<bool>, usize)> = Mutex::new((String::new(), vec![], 0));
fn dir() -> PathBuf { PathBuf::from(std::env::var_os("APPDATA").unwrap_or_default()).join("RemoteMouse") }
fn w(s: &str) -> HSTRING { HSTRING::from(s) }
fn px(v: i32) -> i32 { v * unsafe { GetDpiForSystem() } as i32 / 96 }
fn autostart() -> bool { fs::read(dir().join("settings.json")).ok().and_then(|b| serde_json::from_slice::<serde_json::Value>(&b).ok()).and_then(|v| v["autostart"].as_bool()).unwrap_or(true) }
fn set_autostart(on: bool) {
    let _ = fs::write(dir().join("settings.json"), format!("{{\"autostart\": {on}}}"));
    let Ok(k) = windows_registry::CURRENT_USER.create(RUN) else { return };
    if on { let _ = k.set_string("RemoteMouse", format!("\"{}\" --tray", std::env::current_exe().unwrap().display())); } else { let _ = k.remove_value("RemoteMouse"); }
}
fn ask_show() -> bool {
    let Ok(mut s) = TcpStream::connect_timeout(&([127, 0, 0, 1], PORT).into(), Duration::from_secs(3)) else { return false };
    let _ = s.set_read_timeout(Some(Duration::from_secs(3)));
    let _ = s.write_all(b"GET /show HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n");
    let mut r = String::new(); let _ = s.read_to_string(&mut r);
    r.starts_with("HTTP/1.1 200") && r.ends_with("ok")
}
fn name() -> String { unsafe {
    let mut n = 0; let _ = GetComputerNameExW(ComputerNameDnsHostname, None, &mut n);
    let mut b = vec![0u16; n as usize + 1]; let mut n = b.len() as u32;
    let _ = GetComputerNameExW(ComputerNameDnsHostname, Some(PWSTR(b.as_mut_ptr())), &mut n);
    String::from_utf16_lossy(&b[..n as usize])
} }
fn icon() -> HICON { unsafe { LoadIconW(Some(GetModuleHandleW(None).unwrap().into()), PCWSTR(1 as _)).unwrap_or_default() } }
fn tray(h: HWND, m: NOTIFY_ICON_MESSAGE) -> bool { unsafe {
    let mut d = NOTIFYICONDATAW { cbSize: size_of::<NOTIFYICONDATAW>() as u32, hWnd: h, uID: 1, uFlags: NIF_ICON | NIF_MESSAGE | NIF_TIP, uCallbackMessage: TRAY, hIcon: icon(), ..Default::default() };
    for (i, c) in "Remote Mouse".encode_utf16().enumerate() { d.szTip[i] = c; }
    Shell_NotifyIconW(m, &d).as_bool()
} }
fn refresh(h: HWND) { unsafe {
    let a = APP.get().unwrap();
    let url = { let mut p = a.pairing.lock().unwrap(); if p.expired() { p.new_code(); } format!("http://{}:{PORT}/#pair={}", lan_ip(), p.code()) };
    let mut q = QR.lock().unwrap();
    if q.0 != url {
        let c = qrcode::QrCode::new(&url).unwrap();
        *q = (url.clone(), c.to_colors().iter().map(|c| *c == qrcode::Color::Dark).collect(), c.width());
        let _ = SetDlgItemTextW(h, 11, &w(url.split('#').next().unwrap()));
        let _ = InvalidateRect(Some(h), None, true);
    }
    let n = a.clients.load(SeqCst);
    let _ = SetDlgItemTextW(h, 12, &w(&if n > 0 { format!("● Conectados: {n}") } else { "○ Esperando conexión".into() }));
} }
fn show(h: HWND) { unsafe { let _ = ShowWindow(h, SW_SHOWNORMAL); let _ = SetForegroundWindow(h); } }
unsafe extern "system" fn proc(h: HWND, m: u32, wp: WPARAM, lp: LPARAM) -> LRESULT { unsafe {
    if m == TASKBAR.load(SeqCst) && m != 0 { tray(h, NIM_ADD); return LRESULT(0); }
    match m {
        WM_TIMER => refresh(h),
        SHOW => show(h),
        WM_CLOSE => { let _ = ShowWindow(h, SW_HIDE); }
        WM_DESTROY => { tray(h, NIM_DELETE); PostQuitMessage(0); }
        TRAY if lp.0 as u32 == WM_LBUTTONUP => show(h),
        TRAY if lp.0 as u32 == WM_RBUTTONUP => {
            let menu = CreatePopupMenu().unwrap(); let mut p = POINT::default();
            let _ = AppendMenuW(menu, MF_STRING, 21, w!("Mostrar QR")); let _ = AppendMenuW(menu, MF_STRING, 22, w!("Salir"));
            let _ = GetCursorPos(&mut p); let _ = SetForegroundWindow(h);
            let _ = TrackPopupMenu(menu, TPM_RIGHTBUTTON, p.x, p.y, None, h, None); let _ = DestroyMenu(menu);
        }
        WM_COMMAND => match wp.0 & 0xffff {
            13 => set_autostart(IsDlgButtonChecked(h, 13) == BST_CHECKED.0),
            14 => if MessageBoxW(Some(h), w!("¿Desvincular todos los celulares?"), w!("Desvincular"), MB_YESNO | MB_ICONQUESTION) == IDYES {
                let a = APP.get().unwrap(); let _ = a.pairing.lock().unwrap().revoke_all(); a.revoked.send_modify(|x| *x += 1); },
            21 => show(h), 22 => { let _ = DestroyWindow(h); } _ => {}
        },
        WM_CTLCOLORSTATIC => { SetBkMode(HDC(wp.0 as _), TRANSPARENT); return LRESULT(GetStockObject(WHITE_BRUSH).0 as _); }
        WM_PAINT => {
            let mut ps = PAINTSTRUCT::default(); let dc = BeginPaint(h, &mut ps); let q = QR.lock().unwrap();
            if q.2 > 0 { let s = px(259) / q.2 as i32; let o = (px(320) - s * q.2 as i32) / 2; let b = HBRUSH(GetStockObject(BLACK_BRUSH).0);
                for (i, _) in q.1.iter().enumerate().filter(|x| *x.1) { let (x, y) = (o + (i % q.2) as i32 * s, px(52) + (i / q.2) as i32 * s);
                    FillRect(dc, &RECT { left: x, top: y, right: x + s, bottom: y + s }, b); } }
            let _ = EndPaint(h, &ps);
        }
        _ => return DefWindowProcW(h, m, wp, lp),
    }
    LRESULT(0)
} }
pub fn main() { unsafe {
    let _ = SetCurrentProcessExplicitAppUserModelID(w!("Duver0.RemoteMouse"));
    let _ = fs::create_dir_all(dir());
    let l = match TcpListener::bind(("0.0.0.0", PORT)) { Ok(l) => l, Err(e) => {
        if !ask_show() { MessageBoxW(None, &w(&format!("No se pudo iniciar: el puerto {PORT} está ocupado.\n{e}")), w!("Remote Mouse"), MB_ICONERROR); }
        return;
    } };
    let app = Arc::new(App { pairing: Mutex::new(Pairing::new(dir().join("devices.json"))), backend: Backend::start(|| win::Win, win::WinAudio::new), clients: 0.into(), revoked: Default::default(), name: name(),
        on_show: Box::new(|| { let _ = PostMessageW(Some(HWND(WND.load(SeqCst) as _)), SHOW, WPARAM(0), LPARAM(0)); }) });
    let _ = APP.set(app.clone());
    let hi = GetModuleHandleW(None).unwrap();
    let wc = WNDCLASSW { lpfnWndProc: Some(proc), hInstance: hi.into(), lpszClassName: w!("RemoteMouse"), hIcon: icon(), hCursor: LoadCursorW(None, IDC_ARROW).unwrap(), hbrBackground: HBRUSH(GetStockObject(WHITE_BRUSH).0), ..Default::default() };
    RegisterClassW(&wc);
    let st = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
    let mut r = RECT { left: 0, top: 0, right: px(320), bottom: px(460) }; let _ = AdjustWindowRect(&mut r, st, false);
    let h = CreateWindowExW(WINDOW_EX_STYLE(0), w!("RemoteMouse"), w!("Remote Mouse"), st, CW_USEDEFAULT, CW_USEDEFAULT, r.right - r.left, r.bottom - r.top, None, None, Some(hi.into()), None).unwrap();
    WND.store(h.0 as isize, SeqCst); TASKBAR.store(RegisterWindowMessageW(w!("TaskbarCreated")), SeqCst);
    let font = CreateFontW(-px(15), 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, 0, w!("Segoe UI"));
    for (id, c, t, style, x, y, ww, hh) in [(10, w!("STATIC"), "Escanea con la cámara del celular", 1, 0, 16, 320, 24), (11, w!("STATIC"), "", 1, 0, 322, 320, 22), (12, w!("STATIC"), "", 1, 0, 348, 320, 22),
        (13, w!("BUTTON"), "Iniciar con Windows", BS_AUTOCHECKBOX, 85, 378, 160, 24), (14, w!("BUTTON"), "Desvincular", 0, 110, 412, 100, 30)] {
        let k = CreateWindowExW(WINDOW_EX_STYLE(0), c, &w(t), WS_CHILD | WS_VISIBLE | WINDOW_STYLE(style as u32), px(x), px(y), px(ww), px(hh), Some(h), Some(HMENU(id as _)), Some(hi.into()), None).unwrap();
        SendMessageW(k, WM_SETFONT, Some(WPARAM(font.0 as _)), Some(LPARAM(1)));
    }
    let on = autostart(); set_autostart(on); let _ = CheckDlgButton(h, 13, if on { BST_CHECKED } else { BST_UNCHECKED });
    let hidden = std::env::args().any(|a| a == "--tray") && app.pairing.lock().unwrap().has_devices();
    std::thread::spawn({ let a = app.clone(); move || serve(l, a) });
    let ok = tray(h, NIM_ADD); refresh(h); SetTimer(Some(h), 1, 1000, None);
    if !hidden || !ok { show(h); }
    let mut m = MSG::default();
    while GetMessageW(&mut m, None, 0, 0).as_bool() { if !IsDialogMessageW(h, &m).as_bool() { let _ = TranslateMessage(&m); DispatchMessageW(&m); } }
} }
