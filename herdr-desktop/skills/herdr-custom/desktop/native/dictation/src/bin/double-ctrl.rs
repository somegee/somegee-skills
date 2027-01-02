//! herdr 창이 앞에 있을 때 오른쪽 Ctrl 을 0.5초 안에 두 번 누르면 "tap" 을 찍고 끝난다 (herdr mod 가 다시 띄운다).
//!
//! 어떤 키인지는 오른쪽 Ctrl 인지 아닌지만 보고, 적거나 보내지 않는다.
//! 9분이 지나면 "again"(mod 의 exec 한도가 10분), 띄운 herdr 가 꺼지면 "gone" 을 찍고 끝난다.
#![windows_subsystem = "windows"]

#[path = "../taps.rs"]
mod taps;

use std::mem::size_of;
use std::time::{Duration, Instant};

use taps::Taps;
use windows_sys::Win32::Foundation::{CloseHandle, HWND, INVALID_HANDLE_VALUE, WAIT_TIMEOUT};
use windows_sys::Win32::System::Diagnostics::ToolHelp::{
    CreateToolhelp32Snapshot, PROCESSENTRY32W, Process32FirstW, Process32NextW, TH32CS_SNAPPROCESS,
};
use windows_sys::Win32::System::Threading::{OpenProcess, PROCESS_SYNCHRONIZE, WaitForSingleObject};
use windows_sys::Win32::UI::Input::{
    GetRawInputData, RAWINPUT, RAWINPUTDEVICE, RAWINPUTHEADER, RID_INPUT, RIDEV_INPUTSINK, RIM_TYPEKEYBOARD, RegisterRawInputDevices,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DispatchMessageW, GetForegroundWindow, GetMessageW, GetWindowThreadProcessId, HWND_MESSAGE, MSG, SetTimer, WM_INPUT,
    WM_TIMER,
};

/// 한국어 자판 설정에 따라 오른쪽 Ctrl 이 '한자'로 바뀌어도 자판이 보내는 번호는 같다
const CTRL_SCAN_CODE: u16 = 0x1D;
const KEY_UP: u16 = 1;
const EXTENDED: u16 = 2; // 오른쪽 키
const CHECK_MS: u32 = 1000;
const MAX_LIFE: Duration = Duration::from_secs(540);

fn main() {
    println!("{}", run().map_or_else(|e| format!("error: {e}"), String::from));
}

fn run() -> Result<&'static str, String> {
    let app = app_pid().ok_or("띄운 프로그램을 찾지 못했습니다")?;
    let window = listen_to_keyboard()?;
    unsafe { SetTimer(window, 1, CHECK_MS, None) };
    let (began, mut taps) = (Instant::now(), Taps::default());
    let mut message: MSG = unsafe { std::mem::zeroed() };
    while unsafe { GetMessageW(&mut message, std::ptr::null_mut(), 0, 0) } > 0 {
        match message.message {
            WM_TIMER if !is_alive(app) => return Ok("gone"),
            WM_TIMER if began.elapsed() > MAX_LIFE => return Ok("again"),
            WM_INPUT => {
                let now = began.elapsed().as_millis() as u64;
                if let Some((code, flags)) = read_key(message.lParam)
                    && is_double_tap(&mut taps, code, flags, now)
                    && foreground_pid() == app
                {
                    return Ok("tap");
                }
            }
            _ => {}
        }
        unsafe { DispatchMessageW(&message) };
    }
    Err("키 신호가 끊겼습니다".into())
}

fn is_double_tap(taps: &mut Taps, code: u16, flags: u16, now: u64) -> bool {
    let is_right_ctrl = code == CTRL_SCAN_CODE && flags & EXTENDED != 0;
    match (is_right_ctrl, flags & KEY_UP != 0) {
        (true, true) => return taps.up(now),
        (true, false) => taps.down(now),
        (false, false) => taps.other_key_down(),
        (false, true) => {}
    }
    false
}

/// 이 프로그램을 띄운 herdr-app. 시험할 땐 --pid 로 정한다
fn app_pid() -> Option<u32> {
    let args: Vec<String> = std::env::args().collect();
    if let Some(i) = args.iter().position(|a| a == "--pid") {
        return args.get(i + 1)?.parse().ok();
    }
    let me = std::process::id();
    unsafe {
        let list = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if list == INVALID_HANDLE_VALUE {
            return None;
        }
        let mut entry: PROCESSENTRY32W = std::mem::zeroed();
        entry.dwSize = size_of::<PROCESSENTRY32W>() as u32;
        let mut parent = None;
        let mut has_entry = Process32FirstW(list, &mut entry) != 0;
        while has_entry && parent.is_none() {
            parent = (entry.th32ProcessID == me).then_some(entry.th32ParentProcessID);
            has_entry = Process32NextW(list, &mut entry) != 0;
        }
        CloseHandle(list);
        parent
    }
}

fn is_alive(pid: u32) -> bool {
    unsafe {
        let process = OpenProcess(PROCESS_SYNCHRONIZE, 0, pid);
        if process.is_null() {
            return false;
        }
        let state = WaitForSingleObject(process, 0);
        CloseHandle(process);
        state == WAIT_TIMEOUT
    }
}

fn foreground_pid() -> u32 {
    let mut pid = 0;
    unsafe { GetWindowThreadProcessId(GetForegroundWindow(), &mut pid) };
    pid
}

/// 보이지 않는 창으로 자판 신호를 받는다. 신호를 가로채거나 늦추지 않는다
fn listen_to_keyboard() -> Result<HWND, String> {
    let class: Vec<u16> = "STATIC\0".encode_utf16().collect();
    unsafe {
        let window = CreateWindowExW(
            0, class.as_ptr(), std::ptr::null(), 0, 0, 0, 0, 0, HWND_MESSAGE, std::ptr::null_mut(), std::ptr::null_mut(), std::ptr::null(),
        );
        if window.is_null() {
            return Err("창을 만들지 못했습니다".into());
        }
        let keyboard = RAWINPUTDEVICE { usUsagePage: 1, usUsage: 6, dwFlags: RIDEV_INPUTSINK, hwndTarget: window };
        if RegisterRawInputDevices(&keyboard, 1, size_of::<RAWINPUTDEVICE>() as u32) == 0 {
            return Err("자판 신호를 받지 못했습니다".into());
        }
        Ok(window)
    }
}

fn read_key(handle: isize) -> Option<(u16, u16)> {
    unsafe {
        let mut input: RAWINPUT = std::mem::zeroed();
        let mut size = size_of::<RAWINPUT>() as u32;
        let header = size_of::<RAWINPUTHEADER>() as u32;
        let read = GetRawInputData(handle as _, RID_INPUT, (&raw mut input).cast(), &mut size, header);
        if read == u32::MAX || input.header.dwType != RIM_TYPEKEYBOARD {
            return None;
        }
        let key = input.data.keyboard;
        Some((key.MakeCode, key.Flags))
    }
}
