use crate::{input::Backend, pairing::Pairing, protocol::{Button, Command, parse}};
use axum::{Router, extract::{ConnectInfo, State, ws::{CloseFrame, Message, WebSocket, WebSocketUpgrade}}, http::{HeaderMap, StatusCode, header}, response::{IntoResponse, Response}, routing::get};
use std::{net::SocketAddr, sync::{Arc, Mutex, atomic::{AtomicUsize, Ordering::SeqCst}}, time::{Duration, Instant}};
use tokio::{sync::watch, time::{interval, timeout}};

pub const PORT: u16 = 8765;
const HOSTED: &str = "https://duver0.github.io";
pub struct App { pub pairing: Mutex<Pairing>, pub backend: Backend, pub clients: AtomicUsize, pub revoked: watch::Sender<u64>, pub name: String, pub on_show: Box<dyn Fn() + Send + Sync> }
type S = State<Arc<App>>;
struct Session(Arc<App>, Vec<Button>);
impl Drop for Session { fn drop(&mut self) {
    for b in &self.1 { self.0.backend.send(Command::Button(*b, false)); }
    self.0.clients.fetch_sub(1, SeqCst);
} }
pub fn router(app: Arc<App>) -> Router {
    let file = |t: &'static str, b: &'static [u8]| get(move || async move { ([(header::CONTENT_TYPE, t), (header::CACHE_CONTROL, "no-cache")], b) });
    Router::new()
        .route("/", file("text/html; charset=utf-8", include_bytes!("../../web/index.html")))
        .route("/icon.png", file("image/png", include_bytes!("../../web/icon.png")))
        .route("/icon-square.png", file("image/png", include_bytes!("../../web/icon-square.png")))
        .route("/show", get(show)).route("/ws", get(ws)).with_state(app)
}
async fn show(State(a): S, ConnectInfo(p): ConnectInfo<SocketAddr>) -> Response {
    if !p.ip().is_loopback() { return StatusCode::FORBIDDEN.into_response(); }
    (a.on_show)(); "ok".into_response()
}
async fn ws(State(a): S, h: HeaderMap, up: WebSocketUpgrade) -> Response {
    let get = |k| h.get(k).and_then(|v| v.to_str().ok());
    if h.contains_key(header::ORIGIN) {
        let o = get(header::ORIGIN).unwrap_or("?");
        if o != HOSTED && Some(o) != get(header::HOST).map(|x| format!("http://{x}")).as_deref() { return StatusCode::FORBIDDEN.into_response(); }
    }
    up.max_message_size(8192).max_frame_size(8192).on_upgrade(move |s| session(s, a))
}
async fn close(s: &mut WebSocket) { let _ = s.send(Message::Close(Some(CloseFrame { code: 4001, reason: "".into() }))).await; }
async fn auth(s: &mut WebSocket, a: &App) -> bool {
    let Ok(Some(Ok(Message::Text(m)))) = timeout(Duration::from_secs(10), s.recv()).await else { return false };
    let Ok(v) = serde_json::from_str::<serde_json::Value>(&m) else { return false };
    if let Some(p) = v.get("pair") {
        let r = a.pairing.lock().unwrap().redeem(p.as_str().unwrap_or(""));
        let Ok(Some(t)) = r else { return false };
        return s.send(Message::text(serde_json::json!({"t": "paired", "token": t}).to_string())).await.is_ok();
    }
    v.get("token").and_then(|t| t.as_str()).is_some_and(|t| a.pairing.lock().unwrap().valid(t))
}
async fn state(s: &mut WebSocket, a: &App, c: Option<Command>) -> bool {
    let (volume, muted) = a.backend.audio(c).await;
    s.send(Message::text(serde_json::json!({"t": "state", "volume": volume, "muted": muted, "name": a.name}).to_string())).await.is_ok()
}
async fn session(mut s: WebSocket, a: Arc<App>) {
    let mut revoked = a.revoked.subscribe(); // antes de autenticar: sin carrera con «Desvincular»
    if !auth(&mut s, &a).await { return close(&mut s).await; }
    a.clients.fetch_add(1, SeqCst);
    let mut me = Session(a.clone(), vec![]);
    if !state(&mut s, &a, None).await { return; }
    let (mut tick, mut seen) = (interval(Duration::from_secs(20)), Instant::now());
    loop { tokio::select! {
        _ = revoked.changed() => return close(&mut s).await,
        _ = tick.tick() => { if seen.elapsed() > Duration::from_secs(30) || s.send(Message::Ping(Default::default())).await.is_err() { return; } }
        m = s.recv() => { let Some(Ok(m)) = m else { return }; seen = Instant::now();
            let Message::Text(t) = m else { continue };
            match parse(&t) {
                Some(c @ (Command::Volume(_) | Command::Mute)) => if !state(&mut s, &a, Some(c)).await { return },
                Some(c) => { if let Command::Button(b, d) = c { me.1.retain(|x| *x != b); if d { me.1.push(b) } } a.backend.send(c) }
                None => {}
            } }
    } }
}
pub fn serve(l: std::net::TcpListener, app: Arc<App>) {
    l.set_nonblocking(true).unwrap();
    tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap().block_on(async {
        let l = tokio::net::TcpListener::from_std(l).unwrap();
        axum::serve(l, router(app).into_make_service_with_connect_info::<SocketAddr>()).await.unwrap()
    })
}
pub fn lan_ip() -> String {
    std::net::UdpSocket::bind("0.0.0.0:0").and_then(|s| { s.connect("10.255.255.255:1")?; s.local_addr() }).map(|a| a.ip().to_string()).unwrap_or("127.0.0.1".into())
}
