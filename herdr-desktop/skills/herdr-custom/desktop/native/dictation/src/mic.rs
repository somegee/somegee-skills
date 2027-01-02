//! 기본 마이크를 열어 16kHz mono 소리를 보낸다. Mic 을 버리면 마이크가 꺼진다.
use std::sync::mpsc::{Receiver, channel};

use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use cpal::{ErrorKind, FromSample, Sample, SampleFormat, SizedSample, Stream, StreamConfig};

use crate::resample::Resampler;

pub struct Mic {
    _stream: Stream,
    pub name: String,
    pub chunks: Receiver<Result<Vec<f32>, String>>,
}

pub fn open() -> Result<Mic, String> {
    let device = cpal::default_host().default_input_device().ok_or("마이크를 찾지 못했습니다")?;
    let name = device.description().map(|d| d.name().to_string()).unwrap_or_default();
    let supported = device.default_input_config().map_err(|e| format!("마이크를 열지 못했습니다: {e}"))?;
    let (format, config) = (supported.sample_format(), supported.config());
    let (stream, chunks) = match format {
        SampleFormat::F32 => start::<f32>(&device, config),
        SampleFormat::I16 => start::<i16>(&device, config),
        SampleFormat::I32 => start::<i32>(&device, config),
        SampleFormat::U8 => start::<u8>(&device, config),
        other => Err(format!("모르는 마이크 소리 형식입니다: {other}")),
    }?;
    Ok(Mic { _stream: stream, name, chunks })
}

fn start<T>(device: &cpal::Device, config: StreamConfig) -> Result<(Stream, Receiver<Result<Vec<f32>, String>>), String>
where
    T: SizedSample,
    f32: FromSample<T>,
{
    let (tx, rx) = channel();
    let errors = tx.clone();
    let channels = usize::from(config.channels.max(1));
    let mut resampler = Resampler::new(config.sample_rate);
    let stream = device
        .build_input_stream(
            config,
            move |data: &[T], _: &_| {
                let mono: Vec<f32> = data
                    .chunks(channels)
                    .map(|frame| frame.iter().map(|&s| f32::from_sample(s)).sum::<f32>() / channels as f32)
                    .collect();
                // 받는 쪽이 이미 끝났으면 버린다
                let _ = tx.send(Ok(resampler.push(&mono)));
            },
            move |e| {
                // 소리가 잠깐 밀린 것(Xrun)이나 알림 수준이면 계속 듣는다
                if !matches!(e.kind(), ErrorKind::Xrun | ErrorKind::DeviceChanged | ErrorKind::RealtimeDenied) {
                    let _ = errors.send(Err(format!("마이크가 끊겼습니다: {e}")));
                }
            },
            None,
        )
        .map_err(|e| format!("마이크를 열지 못했습니다: {e}"))?;
    stream.play().map_err(|e| format!("마이크를 켜지 못했습니다: {e}"))?;
    Ok((stream, rx))
}
