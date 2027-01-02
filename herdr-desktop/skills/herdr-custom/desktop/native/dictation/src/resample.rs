//! 마이크 속도(보통 48kHz)의 mono 소리를 받아쓰기용 16kHz 로 바꾼다 (창 씌운 sinc 필터, 조각을 이어서 넣을 수 있음).
use std::f64::consts::PI;

pub const TARGET_RATE: u32 = 16_000;
const ZERO_CROSSINGS: f64 = 12.0;

pub struct Resampler {
    step: f64,
    cutoff: f64,
    half: usize,
    buf: Vec<f32>,
    pos: f64,
}

impl Resampler {
    pub fn new(source_rate: u32) -> Self {
        let step = f64::from(source_rate) / f64::from(TARGET_RATE);
        let cutoff = (1.0 / step).min(1.0) * 0.95;
        let half = (ZERO_CROSSINGS / cutoff).ceil() as usize;
        // 첫 샘플 앞은 무음으로 채운다
        Self { step, cutoff, half, buf: vec![0.0; half], pos: half as f64 }
    }

    pub fn push(&mut self, input: &[f32]) -> Vec<f32> {
        if (self.step - 1.0).abs() < 1e-9 {
            return input.to_vec();
        }
        self.buf.extend_from_slice(input);
        let mut out = Vec::with_capacity((input.len() as f64 / self.step) as usize + 1);
        while self.pos as usize + self.half + 1 < self.buf.len() {
            out.push(self.sample_at(self.pos));
            self.pos += self.step;
        }
        let drop = (self.pos as usize).saturating_sub(self.half).min(self.buf.len());
        self.buf.drain(..drop);
        self.pos -= drop as f64;
        out
    }

    fn sample_at(&self, pos: f64) -> f32 {
        let center = pos as usize;
        let first = center.saturating_sub(self.half - 1);
        let sum: f64 = (first..=center + self.half)
            .map(|i| f64::from(self.buf[i]) * self.weight(i as f64 - pos))
            .sum();
        sum as f32
    }

    fn weight(&self, distance: f64) -> f64 {
        let edge = distance / (self.half as f64 + 1.0);
        if edge.abs() >= 1.0 {
            return 0.0;
        }
        let window = 0.5 + 0.5 * (PI * edge).cos();
        let x = PI * distance * self.cutoff;
        let sinc = if x.abs() < 1e-9 { 1.0 } else { x.sin() / x };
        self.cutoff * sinc * window
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tone(rate: u32, hz: f64, seconds: f64) -> Vec<f32> {
        (0..(f64::from(rate) * seconds) as usize).map(|i| (2.0 * PI * hz * i as f64 / f64::from(rate)).sin() as f32).collect()
    }
    fn rms(x: &[f32]) -> f32 {
        (x.iter().map(|v| v * v).sum::<f32>() / x.len() as f32).sqrt()
    }

    #[test]
    fn keeps_length_and_voice_band() {
        for rate in [44_100, 48_000, 96_000] {
            let out = Resampler::new(rate).push(&tone(rate, 1000.0, 1.0));
            assert!((out.len() as i64 - 16_000).abs() < 30, "{rate}: {}", out.len());
            assert!((rms(&out[500..15_000]) - 0.707).abs() < 0.02, "{rate}: {}", rms(&out));
        }
    }

    #[test]
    fn removes_sound_above_half_the_target_rate() {
        let out = Resampler::new(48_000).push(&tone(48_000, 12_000.0, 1.0));
        assert!(rms(&out[500..15_000]) < 0.01);
    }

    #[test]
    fn chunks_give_the_same_result_as_one_push() {
        let sound = tone(44_100, 440.0, 0.5);
        let whole = Resampler::new(44_100).push(&sound);
        let mut r = Resampler::new(44_100);
        let parts: Vec<f32> = sound.chunks(441).flat_map(|c| r.push(c)).collect();
        assert_eq!(whole.len(), parts.len());
        assert!(whole.iter().zip(&parts).all(|(a, b)| (a - b).abs() < 1e-4));
    }

    #[test]
    fn same_rate_passes_through() {
        assert_eq!(Resampler::new(16_000).push(&[0.1, 0.2]), vec![0.1, 0.2]);
    }
}
