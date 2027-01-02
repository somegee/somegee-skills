//! herdr 말로 쓰기 도우미 — 마이크를 듣고 글로 바꾼다. 소리와 글은 이 PC 밖으로 나가지 않는다.
//!
//! dictation --model ko.tzf --vad silero_vad.onnx --ctl <파일> --state <파일> [--wav <16bit wav>]
//! - ctl: herdr mod 가 쓴다. "run"(1초마다 다시 써서 살아 있음을 알림) · "stop"(멈추고 글로) · "cancel"(버림)
//!   "stop" 다음 줄에 터미널 주소(t7 · 기기/t7)가 있으면 글을 그 터미널에 바로 넣는다(클립보드를 안 거침, Enter 없음)
//! - state: 이 프로그램이 쓴다. 듣는 동안의 임시 글과 소리 크기. 끝나면 두 파일 모두 지운다
//! - 마지막 결과는 표준 출력에 JSON 한 줄: {"text"} · {"cancelled":true} · {"error"}
//!   터미널에 넣었으면 text 옆에 "typed": true, 못 넣었으면 "untyped": 까닭, 보낸 뒤 확인을 못 했으면 "unsure": 까닭
//!   사람이 멈춘 것이 아니면(마이크 끊김·5분 지남) text 옆에 "unasked": 까닭
#![cfg_attr(not(test), windows_subsystem = "windows")]

mod engine;
mod mic;
mod resample;
mod typing;

use std::collections::{HashMap, VecDeque};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime};

use engine::{Shared, lock};
use resample::{Resampler, TARGET_RATE};
use serde_json::{Value, json};
use typing::Typed;

const TICK: Duration = Duration::from_millis(50);
/// 잊고 켜 둬도 여기서 멈추고 글로 바꾼다 (mod 의 exec 제한 10분보다 짧게)
const MAX_LISTEN: Duration = Duration::from_secs(300);
/// mod 가 이만큼 소식이 없으면(앱이 꺼졌거나 다시 읽힘) 마이크를 끄고 버린다
const LOST_AFTER: Duration = Duration::from_secs(8);
const LEVEL_COUNT: usize = 16;
const SILENT_PEAK: f32 = 1e-4;
const SILENT_AFTER: Duration = Duration::from_secs(2);

enum Ctl {
    Run,
    /// 글을 넣을 터미널 주소. 없으면 글만 돌려준다
    Stop(Option<String>),
    Cancel,
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let options: HashMap<&str, &str> =
        args.chunks_exact(2).filter_map(|p| Some((p[0].strip_prefix("--")?, p[1].as_str()))).collect();
    let result = run(&options).unwrap_or_else(|e| json!({ "error": e }));
    println!("{result}");
}

fn run(options: &HashMap<&str, &str>) -> Result<Value, String> {
    let path = |name: &str| options.get(name).map(PathBuf::from).ok_or(format!("--{name} 이 없습니다"));
    let (ctl, state) = (path("ctl")?, path("state")?);
    // 빌드할 때 DICTATION_TEST_WAV 를 주면 마이크 대신 그 파일을 듣는다 (herdr 안에서 끝까지 시험할 때만)
    let source = match options.get("wav").copied().or(option_env!("DICTATION_TEST_WAV")) {
        Some(wav) => Source::Wav { samples: read_wav(Path::new(wav))?, sent: 0, began: Instant::now() },
        None => Source::Mic(mic::open()?),
    };
    let shared = Arc::new(Mutex::new(Shared::default()));
    let worker = engine::start(&path("model")?, &path("vad")?, shared.clone());
    let result = record(source, &shared, worker, CtlFile::new(&ctl, LOST_AFTER), &state);
    for file in [&ctl, &state, &state.with_extension("tmp")] {
        let _ = fs::remove_file(file); // 이미 없으면 그만
    }
    result
}

enum Source {
    Mic(mic::Mic),
    /// 시험용: 소리 파일을 실제 말하는 속도로 흘린다
    Wav { samples: Vec<f32>, sent: usize, began: Instant },
}

impl Source {
    /// 새로 들어온 소리와, 마이크가 끊겼으면 그 까닭
    fn read(&mut self) -> (Vec<f32>, Option<String>) {
        match self {
            Source::Mic(mic) => mic.chunks.try_iter().fold((Vec::new(), None), |(sound, problem), next| match next {
                Ok(chunk) => ([sound, chunk].concat(), problem),
                Err(e) => (sound, Some(e)),
            }),
            Source::Wav { samples, sent, began } => {
                let until = (began.elapsed().as_secs_f64() * f64::from(TARGET_RATE)) as usize;
                let from = *sent;
                *sent = until;
                ((from..until).map(|i| samples.get(i).copied().unwrap_or(0.0)).collect(), None)
            }
        }
    }

    fn name(&self) -> &str {
        match self {
            Source::Mic(mic) => &mic.name,
            Source::Wav { .. } => "wav",
        }
    }
}

fn record(
    mut source: Source,
    shared: &Mutex<Shared>,
    worker: std::thread::JoinHandle<Result<String, String>>,
    mut ctl: CtlFile,
    state: &Path,
) -> Result<Value, String> {
    let began = Instant::now();
    let mic_name = source.name().to_string();
    let mut levels: VecDeque<f32> = VecDeque::from(vec![0.0; LEVEL_COUNT]);
    let mut has_sound = false;
    let mut mic_problem = None;
    let mut is_timeout = false;
    let mut target = None;
    while !worker.is_finished() {
        let (chunk, problem) = source.read();
        has_sound |= chunk.iter().any(|v| v.abs() > SILENT_PEAK);
        levels.pop_back();
        levels.push_front(level(&chunk));
        let (text, is_ready) = {
            let mut now = lock(shared);
            now.audio.extend_from_slice(&chunk);
            (now.text.clone(), now.is_ready)
        };
        let silent = !has_sound && began.elapsed() > SILENT_AFTER;
        write_state(state, &json!({
            "phase": "listening", "ready": is_ready, "text": text, "levels": levels,
            "seconds": began.elapsed().as_secs(), "silent": silent, "mic": mic_name,
        }));
        if problem.is_some() {
            mic_problem = problem; // 그때까지 들은 것은 글로 바꾼다
            break;
        }
        match ctl.read() {
            Ctl::Cancel => return Ok(json!({ "cancelled": true })),
            Ctl::Stop(terminal) => {
                target = terminal;
                break;
            }
            Ctl::Run if began.elapsed() < MAX_LISTEN => std::thread::sleep(TICK),
            Ctl::Run => {
                is_timeout = true;
                break;
            }
        }
    }
    drop(source); // 마이크부터 끈다
    let text = {
        let mut now = lock(shared);
        now.is_stopped = true;
        now.text.clone()
    };
    write_state(state, &json!({ "phase": "finishing", "text": text, "levels": [] }));
    while !worker.is_finished() {
        if matches!(ctl.read(), Ctl::Cancel) {
            return Ok(json!({ "cancelled": true }));
        }
        std::thread::sleep(TICK);
    }
    let text = worker.join().map_err(|_| "받아쓰다가 멈췄습니다".to_string())??;
    match mic_problem {
        Some(e) if text.is_empty() => Err(e),
        Some(e) => Ok(json!({ "text": text, "unasked": e })),
        None if is_timeout => Ok(json!({ "text": text, "unasked": "5분이 지나 듣기를 멈췄습니다" })),
        None => Ok(hand_over(text, target, ctl.path)),
    }
}

fn hand_over(text: String, target: Option<String>, ctl: &Path) -> Value {
    let Some(terminal) = target.filter(|_| !text.is_empty()) else { return json!({ "text": text }) };
    let ctl = ctl.to_path_buf();
    let is_cancelled = move || fs::read_to_string(&ctl).is_ok_and(|signal| signal.trim() == "cancel");
    match typing::type_into(&terminal, &text, is_cancelled) {
        Typed::Done => json!({ "text": text, "typed": true }),
        Typed::Cancelled => json!({ "cancelled": true }),
        Typed::Failed(e) => json!({ "text": text, "untyped": e }),
        Typed::Unsure(e) => json!({ "text": text, "unsure": e }),
    }
}

/// 말소리 크기를 0~1 로 (-55dB 아래는 0, -15dB 부터 1)
fn level(chunk: &[f32]) -> f32 {
    if chunk.is_empty() {
        return 0.0;
    }
    let rms = (chunk.iter().map(|v| v * v).sum::<f32>() / chunk.len() as f32).sqrt();
    let value = ((20.0 * rms.max(1e-6).log10() + 55.0) / 40.0).clamp(0.0, 1.0);
    (value * 100.0).round() / 100.0
}

/// mod 의 신호를 읽는다. mod 가 파일을 바꿔 끼우는 순간엔 파일이 없거나 비어 있으므로 그것만으로는 버리지 않는다
struct CtlFile<'a> {
    path: &'a Path,
    lost_after: Duration,
    written: Option<SystemTime>,
    changed: Instant,
}

impl<'a> CtlFile<'a> {
    fn new(path: &'a Path, lost_after: Duration) -> Self {
        Self { path, lost_after, written: None, changed: Instant::now() }
    }

    fn read(&mut self) -> Ctl {
        let written = fs::metadata(self.path).and_then(|m| m.modified()).ok();
        if written.is_some() && written != self.written {
            self.written = written;
            self.changed = Instant::now();
        }
        let signal = fs::read_to_string(self.path).unwrap_or_default();
        let mut lines = signal.lines().map(str::trim);
        match lines.next().unwrap_or_default() {
            "stop" => Ctl::Stop(lines.next().filter(|t| !t.is_empty()).map(str::to_string)),
            "cancel" => Ctl::Cancel,
            _ if self.changed.elapsed() > self.lost_after => Ctl::Cancel,
            _ => Ctl::Run,
        }
    }
}

/// 반쯤 쓴 파일을 읽지 않게 옆에 쓰고 바꿔 끼운다. 읽는 중이라 못 바꾸면 다음 차례에 쓴다
fn write_state(path: &Path, state: &Value) {
    let tmp = path.with_extension("tmp");
    if fs::write(&tmp, state.to_string()).is_ok() {
        let _ = fs::rename(&tmp, path);
    }
}

fn read_wav(path: &Path) -> Result<Vec<f32>, String> {
    let bytes = fs::read(path).map_err(|e| format!("wav 를 읽지 못했습니다: {e}"))?;
    let data = bytes.windows(4).position(|w| w == b"data").ok_or("wav 가 아닙니다")? + 8;
    let (channels, rate) = (u16::from_le_bytes([bytes[22], bytes[23]]), u32::from_le_bytes([bytes[24], bytes[25], bytes[26], bytes[27]]));
    if channels != 1 || bytes[34] != 16 {
        return Err("16bit mono wav 만 됩니다".into());
    }
    let samples: Vec<f32> = bytes[data..].chunks_exact(2).map(|b| f32::from(i16::from_le_bytes([b[0], b[1]])) / 32768.0).collect();
    Ok(Resampler::new(rate).push(&samples))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn level_goes_from_silence_to_loud() {
        assert_eq!(level(&[]), 0.0);
        assert_eq!(level(&[0.0; 800]), 0.0);
        assert_eq!(level(&[0.5; 800]), 1.0);
        let quiet = level(&[0.01; 800]);
        assert!(quiet > 0.2 && quiet < 0.6, "{quiet}");
    }

    #[test]
    fn words_are_read_and_a_moment_without_the_file_is_not_a_cancel() {
        let path = std::env::temp_dir().join(format!("dictation-ctl-{}", std::process::id()));
        let mut ctl = CtlFile::new(&path, LOST_AFTER);
        assert!(matches!(ctl.read(), Ctl::Run));
        for (text, ok) in [("run", "r"), ("", "r"), ("stop", "s"), ("stop\nbox/t7", "t"), ("cancel", "c")] {
            fs::write(&path, text).unwrap();
            let got = match ctl.read() { Ctl::Run => "r", Ctl::Stop(None) => "s", Ctl::Stop(Some(t)) => { assert_eq!(t, "box/t7"); "t" }, Ctl::Cancel => "c" };
            assert_eq!(got, ok);
        }
        fs::remove_file(&path).unwrap();
    }

    #[test]
    fn a_mod_that_went_quiet_means_cancel() {
        let path = std::env::temp_dir().join(format!("dictation-quiet-{}", std::process::id()));
        fs::write(&path, "run").unwrap();
        let mut ctl = CtlFile::new(&path, Duration::from_millis(60));
        assert!(matches!(ctl.read(), Ctl::Run));
        std::thread::sleep(Duration::from_millis(100));
        assert!(matches!(ctl.read(), Ctl::Cancel));
        fs::remove_file(&path).unwrap();
    }
}
