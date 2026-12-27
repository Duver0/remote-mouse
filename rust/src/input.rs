use crate::protocol::Command;
use std::sync::mpsc::{Sender, channel};
use tokio::sync::oneshot;

pub trait Input { fn run(&mut self, c: Command); }
pub trait Audio { fn get(&mut self) -> Option<(f32, bool)>; fn set(&mut self, v: f32); fn toggle(&mut self); }
/// Entrada y audio van en hilos distintos: un audio lento no frena el cursor.
#[derive(Clone)]
pub struct Backend { input: Sender<Command>, audio: Sender<(Option<Command>, oneshot::Sender<(f32, bool)>)> }
impl Backend {
    pub fn start<I: Input + 'static, A: Audio + 'static>(i: impl FnOnce() -> I + Send + 'static, a: impl FnOnce() -> A + Send + 'static) -> Self {
        let (input, rx) = channel();
        std::thread::spawn(move || { let mut i = i(); for c in rx { i.run(c) } });
        let (audio, rx) = channel::<(Option<Command>, oneshot::Sender<_>)>();
        std::thread::spawn(move || { let mut a = a(); for (c, reply) in rx {
            match c { Some(Command::Volume(v)) => a.set(v), Some(Command::Mute) => a.toggle(), _ => {} }
            let _ = reply.send(a.get().unwrap_or((0.5, false)));
        }});
        Self { input, audio }
    }
    pub fn send(&self, c: Command) { let _ = self.input.send(c); }
    pub async fn audio(&self, c: Option<Command>) -> (f32, bool) {
        let (tx, rx) = oneshot::channel();
        let _ = self.audio.send((c, tx));
        rx.await.unwrap_or((0.5, false))
    }
}
pub struct Fake(pub f32, pub bool);
impl Input for Fake { fn run(&mut self, c: Command) {
    println!("{}", match c {
        Command::Move(x, y) => format!("move {x} {y}"), Command::Scroll(d) => format!("scroll {d}"),
        Command::Button(b, d) => format!("button {} {d}", format!("{b:?}").to_lowercase()),
        Command::Text(t) => format!("text {}", t.chars().map(|c| (c as u32).to_string()).collect::<Vec<_>>().join(",")),
        Command::Combo(k) => format!("combo {}", k.join("+")), _ => return });
}}
impl Audio for Fake { fn get(&mut self) -> Option<(f32, bool)> { Some((self.0, self.1)) } fn set(&mut self, v: f32) { self.0 = v } fn toggle(&mut self) { self.1 = !self.1 } }

#[cfg(windows)]
pub mod win {
    use super::*;
    use crate::protocol::{Button, extended, vk};
    use windows::Win32::{Media::Audio::{*, Endpoints::IAudioEndpointVolume}, System::{Com::*, Shutdown::LockWorkStation}, UI::Input::KeyboardAndMouse::*};
    pub struct Win;
    fn send(i: &[INPUT]) { unsafe { SendInput(i, size_of::<INPUT>() as i32); } }
    fn mouse(f: MOUSE_EVENT_FLAGS, dx: i32, dy: i32, data: i32) {
        send(&[INPUT { r#type: INPUT_MOUSE, Anonymous: INPUT_0 { mi: MOUSEINPUT { dx, dy, mouseData: data as _, dwFlags: f, time: 0, dwExtraInfo: 0 } } }]);
    }
    fn key(v: u16, scan: u16, f: KEYBD_EVENT_FLAGS) -> INPUT {
        INPUT { r#type: INPUT_KEYBOARD, Anonymous: INPUT_0 { ki: KEYBDINPUT { wVk: VIRTUAL_KEY(v), wScan: scan, dwFlags: f, time: 0, dwExtraInfo: 0 } } }
    }
    impl Input for Win { fn run(&mut self, c: Command) { match c {
        Command::Move(x, y) => mouse(MOUSEEVENTF_MOVE, x, y, 0),
        Command::Scroll(d) => mouse(MOUSEEVENTF_WHEEL, 0, 0, d),
        Command::Button(b, d) => mouse(match (b, d) { (Button::Left, true) => MOUSEEVENTF_LEFTDOWN, (Button::Left, _) => MOUSEEVENTF_LEFTUP, (_, true) => MOUSEEVENTF_RIGHTDOWN, _ => MOUSEEVENTF_RIGHTUP }, 0, 0, 0),
        Command::Text(t) => for u in t.encode_utf16() { match u {
            13 => {}
            10 => send(&[key(13, 0, KEYBD_EVENT_FLAGS(0)), key(13, 0, KEYEVENTF_KEYUP)]),
            _ => send(&[key(0, u, KEYEVENTF_UNICODE), key(0, u, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)]) } },
        Command::Combo(k) => {
            if k.len() == 2 && k.iter().any(|x| x == "l") && k.iter().any(|x| x == "win") { unsafe { let _ = LockWorkStation(); } return; }
            let f = |x: &str| if extended(x) { KEYEVENTF_EXTENDEDKEY } else { KEYBD_EVENT_FLAGS(0) };
            let mut v: Vec<_> = k.iter().map(|x| key(vk(x).unwrap(), 0, f(x))).collect();
            v.extend(k.iter().rev().map(|x| key(vk(x).unwrap(), 0, f(x) | KEYEVENTF_KEYUP)));
            send(&v);
        }
        _ => {}
    } } }
    pub struct WinAudio;
    impl WinAudio {
        pub fn new() -> Self { unsafe { let _ = CoInitializeEx(None, COINIT_MULTITHREADED); } Self }
        fn ep(&self) -> windows::core::Result<IAudioEndpointVolume> { unsafe {
            let e: IMMDeviceEnumerator = CoCreateInstance(&MMDeviceEnumerator, None, CLSCTX_ALL)?;
            e.GetDefaultAudioEndpoint(eRender, eMultimedia)?.Activate(CLSCTX_ALL, None)
        } }
    }
    impl Audio for WinAudio {
        fn get(&mut self) -> Option<(f32, bool)> { unsafe { let e = self.ep().ok()?; Some((e.GetMasterVolumeLevelScalar().ok()?, e.GetMute().ok()?.as_bool())) } }
        fn set(&mut self, v: f32) { if let Ok(e) = self.ep() { unsafe { let _ = e.SetMasterVolumeLevelScalar(v, std::ptr::null()); } } }
        fn toggle(&mut self) { if let Ok(e) = self.ep() { unsafe { if let Ok(m) = e.GetMute() { let _ = e.SetMute(!m.as_bool(), std::ptr::null()); } } } }
    }
}
