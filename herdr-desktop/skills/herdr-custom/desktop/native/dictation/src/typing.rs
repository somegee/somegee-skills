//! 받아쓴 글을 클립보드 없이 터미널에 넣는다. `hc connect`(herdr-core)에 보는 사람으로 붙어 붙여넣기와 같은 바이트를 보낸다.
//! Enter 는 보내지 않는다 — 잘못 들은 말이 바로 실행되지 않게.
//!
//! 틀(frame): `[channel u32 LE][kind u8][len u32 LE][payload]`, 0번 channel 은 JSON-RPC (herdr-core wire.rs)

use std::io::{BufRead, BufReader, Read, Write};
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, mpsc};
use std::time::Duration;

use serde_json::{Value, json};

const GENERATION: u32 = 1;
const DATA: u8 = 0;
const CREDIT: u8 = 1;
const CLOSE: u8 = 2;
const MAX_FRAME: usize = 16 << 20;
/// 코어가 처음 보내는 화면은 늘 이 표시(win32 키 모드 켜짐·꺼짐)를 뒤에 달고 온다
const PAINT_END: &[u8] = b"\x1b[?9001";
const BRACKETED_ON: &[u8] = b"\x1b[?2004h";
/// 원격 기기가 답하지 않아도 여기서 그만둔다
const DEADLINE: Duration = Duration::from_secs(8);
/// 창 없는 프로그램이 콘솔 프로그램을 띄울 때 검은 창이 번쩍이지 않게
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

pub enum Typed {
    Done,
    /// 보내기 직전에 사람이 버렸다
    Cancelled,
    /// 보내지 못했다 — 터미널엔 아무것도 안 들어갔다
    Failed(String),
    /// 보낸 뒤 답을 못 받았다 — 들어갔을 수도 있어 다시 넣으면 두 번이 된다
    Unsure(String),
}

pub fn type_into(terminal: &str, text: &str, is_cancelled: impl Fn() -> bool + Send + 'static) -> Typed {
    let mut child = match spawn_hc() {
        Ok(child) => child,
        Err(e) => return Typed::Failed(e),
    };
    let (Some(input), Some(output)) = (child.stdin.take(), child.stdout.take()) else {
        return Typed::Failed("herdr 코어와 말을 주고받지 못했습니다".into());
    };
    let is_sent = Arc::new(AtomicBool::new(false));
    let sending = is_sent.clone();
    let (done, result) = mpsc::channel();
    let (terminal, text) = (terminal.to_string(), text.to_string());
    std::thread::spawn(move || {
        let _ = done.send(deliver(BufReader::new(output), input, &terminal, &text, is_cancelled, &sending)); // 기다리다 그만뒀으면 받을 곳이 없다
    });
    let result = result.recv_timeout(DEADLINE).unwrap_or_else(|_| Err("herdr 코어가 답하지 않습니다".into()));
    let _ = child.kill(); // 이미 끝났으면 그만
    let _ = child.wait();
    match result {
        Ok(true) => Typed::Done,
        Ok(false) => Typed::Cancelled,
        Err(e) if is_sent.load(Ordering::SeqCst) => Typed::Unsure(e),
        Err(e) => Typed::Failed(e),
    }
}

fn spawn_hc() -> Result<std::process::Child, String> {
    let installed = std::env::var_os("LOCALAPPDATA").map(|dir| PathBuf::from(dir).join("Programs/herdr-core/hc.exe"));
    let mut problem = String::new();
    for program in std::iter::once(PathBuf::from("hc")).chain(installed) {
        let mut command = Command::new(program);
        command.arg("connect").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null());
        #[cfg(windows)]
        std::os::windows::process::CommandExt::creation_flags(&mut command, CREATE_NO_WINDOW);
        match command.spawn() {
            Ok(child) => return Ok(child),
            Err(e) => problem = e.to_string(),
        }
    }
    Err(format!("hc 를 실행하지 못했습니다: {problem}"))
}

/// 넣었으면 true, 보내기 직전에 버렸으면 false. is_sent 는 글을 보내기 시작할 때 켠다
fn deliver(
    mut from: impl BufRead,
    mut to: impl Write,
    terminal: &str,
    text: &str,
    is_cancelled: impl Fn() -> bool,
    is_sent: &AtomicBool,
) -> Result<bool, String> {
    let hello = request(1, "hello", json!({ "framed": true, "generation": GENERATION }));
    writeln!(to, "{hello}").and_then(|()| to.flush()).map_err(lost)?;
    let mut line = String::new();
    from.read_line(&mut line).map_err(lost)?;
    answer(&serde_json::from_str(&line).map_err(lost)?)?;

    let mut link = Link { from, to, paint: Vec::new() };
    // 지금 크기 그대로 붙어야 앱 화면이 흔들리지 않는다(글을 보내는 순간 이 연결의 크기가 기준이 된다)
    let size = link.call(2, "terminal.get", json!({ "terminal": terminal }))?;
    let attach = json!({ "terminal": terminal, "cols": size["cols"], "rows": size["rows"], "resumed": true });
    let channel = link.call(3, "terminal.attach", attach)?["channel"].as_u64().ok_or("herdr 코어의 답을 읽지 못했습니다")? as u32;
    while !contains(&link.paint, PAINT_END) {
        link.read()?;
    }
    let bytes = paste_bytes(contains(&link.paint, BRACKETED_ON), text);
    if is_cancelled() {
        return Ok(false);
    }
    is_sent.store(true, Ordering::SeqCst);
    link.send(channel, DATA, &bytes)?;
    link.call(4, "terminal.get", json!({ "terminal": terminal }))?; // 차례대로 처리하므로 답이 오면 글도 들어간 것이다
    let _ = link.send(channel, CLOSE, &[]); // 글은 이미 들어갔다. 곧 연결째 끊는다
    Ok(true)
}

struct Link<R, W> {
    from: R,
    to: W,
    paint: Vec<u8>,
}

impl<R: Read, W: Write> Link<R, W> {
    fn send(&mut self, channel: u32, kind: u8, payload: &[u8]) -> Result<(), String> {
        self.to.write_all(&encode(channel, kind, payload)).and_then(|()| self.to.flush()).map_err(lost)
    }

    fn call(&mut self, id: u64, method: &str, params: Value) -> Result<Value, String> {
        self.send(0, DATA, request(id, method, params).to_string().as_bytes())?;
        loop {
            if let Some(reply) = self.read()?.filter(|reply| reply["id"] == id) {
                return answer(&reply);
            }
        }
    }

    /// 틀 하나. 0번 channel 이면 그 JSON, 화면이면 모아 둔다
    fn read(&mut self) -> Result<Option<Value>, String> {
        let mut head = [0u8; 9];
        self.from.read_exact(&mut head).map_err(lost)?;
        let channel = u32::from_le_bytes([head[0], head[1], head[2], head[3]]);
        let size = u32::from_le_bytes([head[5], head[6], head[7], head[8]]) as usize;
        if size > MAX_FRAME {
            return Err("herdr 코어의 답을 읽지 못했습니다".into());
        }
        let mut payload = vec![0; size];
        self.from.read_exact(&mut payload).map_err(lost)?;
        match (channel, head[4]) {
            (0, _) => serde_json::from_slice(&payload).map(Some).map_err(lost),
            (_, CLOSE) => Err("터미널이 닫혔습니다".into()),
            (_, DATA) => {
                self.paint.extend_from_slice(&payload);
                self.send(channel, CREDIT, &(size as u32).to_le_bytes())?; // 받았다고 해야 큰 화면의 나머지가 온다
                Ok(None)
            }
            _ => Ok(None),
        }
    }
}

fn encode(channel: u32, kind: u8, payload: &[u8]) -> Vec<u8> {
    [&channel.to_le_bytes()[..], &[kind], &(payload.len() as u32).to_le_bytes(), payload].concat()
}

fn request(id: u64, method: &str, params: Value) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "method": method, "params": params })
}

fn answer(reply: &Value) -> Result<Value, String> {
    match reply.get("error") {
        Some(e) => Err(format!("herdr 코어: {}", e["message"].as_str().unwrap_or("알 수 없는 오류"))),
        None => Ok(reply["result"].clone()),
    }
}

/// 터미널 앱의 붙여넣기와 같은 모양. 줄바꿈·제어 글자는 Enter 나 단축키로 읽힐 수 있어 빈칸으로 바꾼다
fn paste_bytes(is_bracketed: bool, text: &str) -> Vec<u8> {
    let text: String = text.chars().map(|c| if c.is_control() { ' ' } else { c }).collect();
    if is_bracketed { format!("\x1b[200~{text}\x1b[201~").into_bytes() } else { text.into_bytes() }
}

fn contains(bytes: &[u8], word: &[u8]) -> bool {
    bytes.windows(word.len()).any(|w| w == word)
}

fn lost(e: impl std::fmt::Display) -> String {
    format!("herdr 코어와 연결이 끊겼습니다: {e}")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn reply(id: u64, result: Value) -> Vec<u8> {
        encode(0, DATA, json!({ "id": id, "result": result }).to_string().as_bytes())
    }

    fn try_deliver(core: &[u8], sent: &mut Vec<u8>, text: &str, is_cancelled: bool) -> (Result<bool, String>, bool) {
        let is_sent = AtomicBool::new(false);
        let result = deliver(core, sent, "t1", text, || is_cancelled, &is_sent);
        (result, is_sent.load(Ordering::SeqCst))
    }

    fn core_says(paint: &[&[u8]]) -> Vec<u8> {
        let hello = b"{\"id\":1,\"result\":{}}\n".to_vec();
        let paint = paint.iter().flat_map(|part| encode(7, DATA, part)).collect();
        let size = json!({ "cols": 90, "rows": 20 });
        [hello, reply(2, size.clone()), reply(3, json!({ "channel": 7 })), paint, reply(4, size)].concat()
    }

    #[test]
    fn text_goes_in_as_a_paste_without_enter_and_keeps_the_size() {
        let mut sent = Vec::new();
        // 표시가 조각 사이에서 잘려 와도 찾는다
        let core = core_says(&[b"screen\x1b[?20", b"04h\x1b[?90", b"01l"]);
        assert_eq!(try_deliver(&core, &mut sent, "가 나", false), (Ok(true), true));
        assert!(contains(&sent, &encode(7, DATA, "\x1b[200~가 나\x1b[201~".as_bytes())));
        assert!(contains(&sent, br#""cols":90"#) && contains(&sent, br#""resumed":true"#));
        assert!(sent.ends_with(&encode(7, CLOSE, &[])));
    }

    #[test]
    fn a_program_that_did_not_ask_for_paste_marks_gets_plain_text() {
        let mut sent = Vec::new();
        assert_eq!(try_deliver(&core_says(&[b"\x1b[?9001h"]), &mut sent, "ls", false), (Ok(true), true));
        assert!(contains(&sent, &encode(7, DATA, b"ls")));
    }

    #[test]
    fn control_characters_never_reach_the_terminal() {
        assert_eq!(paste_bytes(false, "a\r\nb\x1b[201~\x03"), b"a  b [201~ ");
    }

    #[test]
    fn thrown_away_just_before_sending_types_nothing() {
        let mut sent = Vec::new();
        assert_eq!(try_deliver(&core_says(&[b"\x1b[?9001l"]), &mut sent, "ls", true), (Ok(false), false));
        assert!(!contains(&sent, &encode(7, DATA, b"ls")));
    }

    #[test]
    fn a_line_lost_after_sending_is_told_apart_from_one_lost_before() {
        let core = core_says(&[b"\x1b[?9001l"]);
        let (result, is_sent) = try_deliver(&core[..core.len() - 3], &mut Vec::new(), "ls", false);
        assert!(result.is_err() && is_sent);
        let (result, is_sent) = try_deliver(b"", &mut Vec::new(), "ls", false);
        assert!(result.is_err() && !is_sent);
    }

    #[test]
    fn problems_are_told_not_swallowed() {
        let hello = &b"{\"id\":1,\"result\":{}}\n"[..];
        let gone = [hello, &encode(0, DATA, br#"{"id":2,"error":{"message":"not_found"}}"#)].concat();
        assert!(try_deliver(&gone, &mut Vec::new(), "a", false).0.unwrap_err().contains("not_found"));
        let closed = [hello, &reply(2, json!({})), &encode(7, CLOSE, b"{}")].concat();
        assert!(try_deliver(&closed, &mut Vec::new(), "a", false).0.unwrap_err().contains("닫혔습니다"));
    }
}
