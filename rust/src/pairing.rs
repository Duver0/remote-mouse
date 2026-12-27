use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use sha2::{Digest, Sha256};
use std::{collections::BTreeSet, fs, io, path::PathBuf, time::{Duration, Instant}};
use subtle::ConstantTimeEq;

pub const PAIR_TTL: Duration = Duration::from_secs(300);
fn random(n: usize) -> String {
    let mut b = vec![0u8; n];
    getrandom::fill(&mut b).expect("RNG del sistema");
    URL_SAFE_NO_PAD.encode(b)
}
pub fn digest(t: &str) -> String { Sha256::digest(t.as_bytes()).iter().map(|b| format!("{b:02x}")).collect() }

pub struct Pairing { path: PathBuf, devices: BTreeSet<String>, code: String, expires: Instant }
impl Pairing {
    pub fn new(path: PathBuf) -> Self {
        let devices = fs::read(&path).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or_default();
        Self { path, devices, code: random(16), expires: Instant::now() + PAIR_TTL }
    }
    pub fn code(&self) -> &str { &self.code }
    pub fn has_devices(&self) -> bool { !self.devices.is_empty() }
    pub fn new_code(&mut self) { self.code = random(16); self.expires = Instant::now() + PAIR_TTL; }
    pub fn expired(&self) -> bool { Instant::now() > self.expires }
    fn save(&self, d: &BTreeSet<String>) -> io::Result<()> {
        if let Some(p) = self.path.parent() { fs::create_dir_all(p)?; }
        let tmp = self.path.with_extension("tmp");
        fs::write(&tmp, serde_json::to_vec(d)?)?;
        fs::rename(tmp, &self.path)
    }
    pub fn redeem(&mut self, code: &str) -> io::Result<Option<String>> {
        if self.expired() || !bool::from(code.as_bytes().ct_eq(self.code.as_bytes())) { return Ok(None); }
        let token = random(32);
        let mut d = self.devices.clone();
        d.insert(digest(&token));
        self.save(&d)?;
        self.devices = d;
        self.new_code();
        Ok(Some(token))
    }
    pub fn valid(&self, t: &str) -> bool { self.devices.contains(&digest(t)) }
    pub fn revoke_all(&mut self) -> io::Result<()> {
        self.devices.clear();
        self.new_code();
        self.save(&self.devices)
    }
}
