use serde::{Deserialize, Serialize};
#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum Button { Left, Right }
#[derive(Deserialize)]
#[serde(tag = "t", rename_all = "lowercase")]
enum Raw { Move { dx: f64, dy: f64 }, Button { b: Button, down: bool }, Scroll { dy: f64 }, Text { v: String }, Combo { keys: Vec<String> }, Volume { level: f64 }, Mute }
#[derive(Debug, PartialEq)]
pub enum Command { Move(i32, i32), Button(Button, bool), Scroll(i32), Text(String), Combo(Vec<String>), Volume(f32), Mute }

pub fn vk(k: &str) -> Option<u16> {
    Some(match k {
        "ctrl" => 0x11, "alt" => 0x12, "shift" => 0x10, "win" => 0x5B, "esc" => 0x1B, "tab" => 9, "enter" => 13,
        "backspace" => 8, "space" => 0x20, "delete" => 0x2E, "home" => 0x24, "end" => 0x23, "pageup" => 0x21,
        "pagedown" => 0x22, "left" => 0x25, "up" => 0x26, "right" => 0x27, "down" => 0x28,
        _ => match k.as_bytes() {
            [c] if c.is_ascii_lowercase() || c.is_ascii_digit() => c.to_ascii_uppercase() as u16,
            [b'f', n @ b'1'..=b'9'] => 0x6F + (n - b'0') as u16,
            [b'f', b'1', n @ b'0'..=b'2'] => 0x79 + (n - b'0') as u16,
            _ => return None,
        },
    })
}
pub fn extended(k: &str) -> bool { matches!(k, "win"|"delete"|"home"|"end"|"pageup"|"pagedown"|"left"|"up"|"right"|"down") }
fn px(v: f64, m: f64) -> i32 { v.clamp(-m, m).round_ties_even() as i32 }

pub fn parse(s: &str) -> Option<Command> {
    // serde acepta ["mute"] para enums con etiqueta interna; Python no.
    if !s.trim_start().starts_with('{') { return None; }
    Some(match serde_json::from_str(s).ok()? {
        Raw::Move { dx, dy } => Command::Move(px(dx, 2000.), px(dy, 2000.)),
        Raw::Button { b, down } => Command::Button(b, down),
        Raw::Scroll { dy } => Command::Scroll(px(dy, 1200.)),
        Raw::Text { v } if v.chars().count() <= 1000 => Command::Text(v),
        Raw::Combo { keys } if (1..=5).contains(&keys.len()) && keys.iter().all(|k| vk(k).is_some()) => Command::Combo(keys),
        Raw::Volume { level } => Command::Volume(level.clamp(0., 1.) as f32),
        Raw::Mute => Command::Mute,
        _ => return None,
    })
}
