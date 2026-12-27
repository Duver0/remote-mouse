#![cfg_attr(windows, windows_subsystem = "windows")]
use remote_mouse::{input::*, pairing::Pairing, server::*};
use std::{net::TcpListener, sync::{Arc, Mutex}};
#[cfg(windows)] mod ui;
fn main() {
    #[cfg(windows)] ui::main();
    #[cfg(not(windows))] {
        let a: Vec<_> = std::env::args().collect();
        let p = Pairing::new(a[1].clone().into());
        eprintln!("{}", p.code());
        let app = Arc::new(App { pairing: Mutex::new(p), backend: Backend::start(|| Fake(0., false), || Fake(0.5, false)), clients: 0.into(), revoked: Default::default(), name: "x".into(), on_show: Box::new(|| println!("show")) });
        let b = app.clone();
        std::thread::spawn(move || for _ in std::io::stdin().lines() { b.pairing.lock().unwrap().revoke_all().unwrap(); b.revoked.send_modify(|x| *x += 1); });
        serve(TcpListener::bind(("127.0.0.1", a[2].parse().unwrap())).unwrap(), app);
    }
}
