//! 받아쓰기: 말하는 동안은 임시 글을 내고, 멈추면 전체를 다시 들어 정확한 글을 만든다.
use std::path::Path;
use std::sync::{Arc, Mutex};
use std::thread::{sleep, spawn, JoinHandle};
use std::time::{Duration, Instant};

use tinyasr::{DEFAULT_BEAM, Event, Models, Options, Session, Transcription, Word};

const LANG: &str = "ko";
const LIVE_BEAM: usize = 1;
const MAX_THREADS: usize = 4;
/// 밀린 소리는 이만큼(0.48초)씩 넣는다 — 그래야 멈춤을 제때 본다
const LIVE_STEP: usize = 7_680;
const IDLE: Duration = Duration::from_millis(20);

/// 소리를 넣는 쪽과 받아쓰는 쪽이 같이 보는 것
#[derive(Default)]
pub struct Shared {
    pub audio: Vec<f32>,
    pub text: String,
    pub is_ready: bool,
    pub is_stopped: bool,
}

#[derive(Default, Clone)]
struct Live {
    fixed: Vec<Word>,
    open: Vec<Word>,
}

impl Live {
    fn apply(self, event: Event) -> Live {
        match event {
            Event::Commit(words) => Live { fixed: [self.fixed, words].concat(), open: vec![] },
            Event::Replace(words) => Live { fixed: words, open: vec![] },
            Event::Partial { open, tail } => Live { open: [open, tail].concat(), ..self },
            Event::Eou { .. } => self,
        }
    }

    fn text(&self) -> String {
        join_words(self.fixed.iter().chain(&self.open))
    }
}

/// join 이 켜진 낱말(한국어 음절·조사)은 앞말에 붙여 쓴다
fn join_words<'a>(words: impl Iterator<Item = &'a Word>) -> String {
    words.fold(String::new(), |mut text, word| {
        if !text.is_empty() && !word.join {
            text.push(' ');
        }
        text.push_str(&word.text);
        text
    })
}

/// 여러 줄·제어 문자가 터미널에 명령으로 들어가지 않게 한 줄로 만든다
fn one_line(text: &str) -> String {
    text.split(|c: char| c.is_whitespace() || c.is_control()).filter(|s| !s.is_empty()).collect::<Vec<_>>().join(" ")
}

pub fn start(model: &Path, vad: &Path, shared: Arc<Mutex<Shared>>) -> JoinHandle<Result<String, String>> {
    let (model, vad) = (model.to_path_buf(), vad.to_path_buf());
    spawn(move || {
        let mut models = Models::load_file(&model, &vad).map_err(|e| format!("받아쓰기 모델을 읽지 못했습니다: {e}"))?;
        models.set_threads(std::thread::available_parallelism().map_or(1, |n| n.get().min(MAX_THREADS)));
        lock(&shared).is_ready = true;
        let live = listen(&models, &shared)?;
        let audio = std::mem::take(&mut lock(&shared).audio);
        let text = transcribe(&models, &audio)?;
        // 아주 짧은 말은 다시 듣기가 빈 글을 낼 때가 있어, 그러면 말하는 동안 받아쓴 글을 쓴다
        Ok(one_line(if text.is_empty() { &live } else { &text }))
    })
}

fn listen(models: &Models, shared: &Mutex<Shared>) -> Result<String, String> {
    let began = Instant::now();
    let options = Options { clock: Some(Box::new(move || began.elapsed().as_secs_f64())), beam: LIVE_BEAM, ..Options::default() };
    let mut session = Session::new(models, LANG, options)?;
    let mut live = Live::default();
    let mut fed = 0;
    loop {
        let (chunk, is_stopped) = {
            let now = lock(shared);
            (now.audio[fed..now.audio.len().min(fed + LIVE_STEP)].to_vec(), now.is_stopped)
        };
        if is_stopped {
            return Ok(live.text());
        }
        if chunk.is_empty() {
            sleep(IDLE);
            continue;
        }
        fed += chunk.len();
        let events = session.push(&chunk);
        if !events.is_empty() {
            live = events.into_iter().fold(live, Live::apply);
            lock(shared).text = one_line(&live.text());
        }
    }
}

fn transcribe(models: &Models, audio: &[f32]) -> Result<String, String> {
    let mut file = Transcription::new(models, LANG, DEFAULT_BEAM)?;
    file.push(audio);
    file.finish();
    let words: Vec<Word> = file.flatten().collect();
    Ok(join_words(words.iter()))
}

/// 다른 쪽이 도중에 죽었어도 값은 쓸 수 있다
pub fn lock(shared: &Mutex<Shared>) -> std::sync::MutexGuard<'_, Shared> {
    shared.lock().unwrap_or_else(|e| e.into_inner())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn word(text: &str, join: bool) -> Word {
        Word { text: text.into(), start: 0.0, end: 0.0, join }
    }

    #[test]
    fn joins_particles_without_space() {
        let words = [word("서버", false), word("를", true), word("봐줘", false)];
        assert_eq!(join_words(words.iter()), "서버를 봐줘");
    }

    #[test]
    fn partial_is_replaced_and_commit_stays() {
        let live = Live::default()
            .apply(Event::Partial { open: vec![word("안", false)], tail: vec![] })
            .apply(Event::Commit(vec![word("안녕", false)]))
            .apply(Event::Partial { open: vec![word("하세", true)], tail: vec![word("요", true)] });
        assert_eq!(live.text(), "안녕하세요");
    }

    #[test]
    fn output_is_always_one_line() {
        assert_eq!(one_line(" rm\n\r 가\u{1b}[나\t다 "), "rm 가 [나 다");
    }
}
