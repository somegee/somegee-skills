//! 같은 키를 짧게 두 번 눌렀는지 가린다. 사이에 다른 키를 누르면(Ctrl+C 등) 세지 않는다.

/// 첫 누름부터 둘째 누름까지, 그리고 한 번 누르고 있는 시간의 한도
pub const WINDOW_MS: u64 = 500;

#[derive(Default)]
pub struct Taps {
    first: Option<u64>,
    down: Option<u64>,
    /// 누른 채 다른 키를 눌렀다 — 뗄 때까지 무시
    is_combo: bool,
}

impl Taps {
    pub fn other_key_down(&mut self) {
        *self = Taps { first: None, down: self.down, is_combo: self.down.is_some() };
    }

    pub fn down(&mut self, at: u64) {
        if self.down.is_none() {
            self.down = Some(at); // 누르고 있으면 계속 오는 반복 신호는 무시
        }
    }

    /// 두 번째로 뗀 순간이면 true
    pub fn up(&mut self, at: u64) -> bool {
        let (began, is_combo) = (self.down.take(), std::mem::take(&mut self.is_combo));
        let Some(began) = began.filter(|b| !is_combo && at.saturating_sub(*b) <= WINDOW_MS) else {
            self.first = None;
            return false;
        };
        let is_second = self.first.is_some_and(|first| began.saturating_sub(first) <= WINDOW_MS);
        self.first = (!is_second).then_some(began);
        is_second
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tap(taps: &mut Taps, at: u64) -> bool {
        taps.down(at);
        taps.up(at + 60)
    }

    #[test]
    fn two_quick_taps_count_once() {
        let mut taps = Taps::default();
        assert!(!tap(&mut taps, 1000));
        assert!(tap(&mut taps, 1400));
        assert!(!tap(&mut taps, 1700)); // 세 번째는 새로 세기 시작
        assert!(tap(&mut taps, 1900));
    }

    #[test]
    fn slow_taps_do_not_count_but_start_over() {
        let mut taps = Taps::default();
        assert!(!tap(&mut taps, 1000));
        assert!(!tap(&mut taps, 1501));
        assert!(tap(&mut taps, 1900));
    }

    #[test]
    fn combos_and_keys_in_between_do_not_count() {
        let mut taps = Taps::default();
        tap(&mut taps, 1000);
        taps.down(1200);
        taps.other_key_down(); // Ctrl+C
        taps.down(1230);
        assert!(!taps.up(1300));
        assert!(!tap(&mut taps, 1400));
        taps.other_key_down();
        assert!(!tap(&mut taps, 1600));
    }

    #[test]
    fn holding_the_key_does_not_count() {
        let mut taps = Taps::default();
        tap(&mut taps, 1000);
        taps.down(1200);
        (1..30).for_each(|i| taps.down(1200 + i * 30));
        assert!(!taps.up(2100));
    }

    #[test]
    fn a_release_without_a_press_is_ignored() {
        let mut taps = Taps::default();
        assert!(!taps.up(1000));
        assert!(!tap(&mut taps, 1100));
    }
}
