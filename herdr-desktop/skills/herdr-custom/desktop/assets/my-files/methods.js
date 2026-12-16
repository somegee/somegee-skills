  // ---- [herdr-custom my-files] 경로 입력·받기·열기·우클릭 메뉴 ----
  // 경로 입력: 폴더면 그 폴더를 맨 위로, 파일이면 그 폴더로 옮긴 뒤 받기·열기, 없으면 경고
  goTo(raw, cx) {
    if (!raw) return;
    const on = baseLocation().on;
    cx.spawn(async cx => {
      try {
        const [kind, path] = await mfResolve(raw, on);
        if (kind === "d") mfJumpTo(path);
        else if (kind === "f") { mfJumpTo(mfParentDir(path)); await this.fileAction(path, on, cx, {}); }
        else notify({ title: "경로를 찾지 못했습니다", body: raw + (on ? " (" + on + ")" : ""), level: "warning" });
      } catch (e) { notify({ title: "경로 이동 실패", body: String(e).slice(0, 300), level: "error" }); }
      finally { this.refresh(cx); cx.notify(); }
    });
  }

  // 줄 클릭: 이 컴퓨터 파일은 기본 프로그램으로(설정 my-files.clickPreview 면 글자 미리보기), 원격 파일은 받기·열기
  mfClick(path, full, cx) {
    if (!this.on && shared(MF_CLICK_PREVIEW) === true) { this.show(path, cx); return; }
    cx.spawn(async cx => this.fileAction(full, this.on, cx, {}));
  }

  // 원격 파일: 처음엔 저장 위치를 골라 받는다. 받아 둔 파일은 바로 열고, 원격이 바뀌었으면 받기만 한다
  // (이미 열어 둔 창에서 새로고침하면 보이게 — force 면 받은 뒤 연다). ask: 받아 둔 게 있어도 위치를 다시 고른다.
  async fileAction(full, on, cx, { ask, force } = {}) {
    if (!on) {
      try { await mfOpenLocal(full); } catch (e) { notify({ title: "열기 실패", body: String(e).slice(0, 300), level: "error" }); }
      return;
    }
    const k = mfKey(on, full);
    if (this.mfWorking.has(k)) return;
    this.mfWorking.add(k);
    const fetching = async (dest, st) => {
      if (st.size > MF_WARN_BYTES) notify({ title: "큰 파일을 받는 중", body: mfBaseName(full) + " · " + mfMB(st.size), level: "info", timeout: MF_CHANGED_MS });
      this.mfBusy.add(k); cx.notify();
      try { await mfFetchTo(on, full, dest); } finally { this.mfBusy.delete(k); cx.notify(); }
    };
    try {
      const unix = await mfCheckUnix(on);
      if (unix !== true) { notify({ title: "받을 수 없는 기기", body: unix, level: "warning" }); return; }
      const st = await mfRemoteStat(full, on);
      if (st.size > MF_MAX_BYTES) {
        notify({ title: "너무 큰 파일", body: mfBaseName(full) + " · " + mfMB(st.size) + " — " + mfMB(MF_MAX_BYTES) + " 넘는 파일은 받지 않습니다", level: "warning" });
        return;
      }
      const rec = mfDownloads()[k];
      if (rec && !ask && await mfLocalExists(rec.local)) {
        if (rec.size !== st.size || rec.mtime !== st.mtime) {
          await fetching(rec.local, st);
          mfRemember(on, full, { ...rec, ...st, changedAt: Date.now() });
          if (!force) { mfChangedNote(rec.local); return; }
        }
        await mfOpenLocal(rec.local);
        return;
      }
      const dest = await mfSaveAs(mfBaseName(full));
      if (!dest) return;
      setShared(MF_LAST_DIR, mfParentDir(dest));
      await fetching(dest, st);
      mfRemember(on, full, { local: dest, ...st, at: Date.now(), changedAt: Date.now(), follow: true });
      notify({ title: "받았습니다 — 다시 누르면 열립니다", body: dest + " · 원본이 바뀌면 자동으로 따라 받습니다", level: "success", timeout: 5000 });
    } catch (e) {
      notify({ title: "받기 실패", body: String(e).slice(0, 300), level: "error" });
    } finally { this.mfWorking.delete(k); cx.notify(); }
  }

  mfCopy(full, cx) {
    const shown = this.on ? full : mfWinPath(full);
    cx.write_to_clipboard(shown);
    notify({ title: "경로를 복사했습니다", body: shown, timeout: MF_CHANGED_MS });
  }

  mfItem(path, id, label, fn, t) {
    return div().id(`fm-${id}-${path}`).px(8).py(3).rounded(6).cursor_pointer().text_size(11.5)
      .bg(t.hover).hover(s => s.text_color(t.foreground)).text_color(t.muted)
      .on_click((_e, cx) => { this.mfMenu = null; fn(cx); cx.notify(); }).child(label);
  }

  // 폴더 우클릭: 전체 경로 복사 · 이 폴더를 맨 위로
  dirMenuRow(path, full, t) {
    return h_flex().id(`fm-menu-${path}`).flex_wrap().gap(4).pl(26).pr(8).py(4).flex_none()
      .child(this.mfItem(path, "copy", "전체 경로 복사", cx => this.mfCopy(full, cx), t))
      .child(this.mfItem(path, "root", "이 폴더를 맨 위로", cx => { mfJumpTo(full); this.refresh(cx); }, t));
  }

  // 파일 우클릭: 받기/열기 · 다른 위치로 받기 · 폴더에서 보기 · 따라가기 · 글자 미리보기 · 전체 경로 복사 · 클릭 동작 바꾸기
  menuRow(path, full, t) {
    const on = this.on, rec = on ? mfDownloads()[mfKey(on, full)] : null, preview = shared(MF_CLICK_PREVIEW) === true;
    return h_flex().id(`fm-menu-${path}`).flex_wrap().gap(4).pl(26).pr(8).py(4).flex_none()
      .child(this.mfItem(path, "open", on && !rec ? "받기" : "열기", cx => cx.spawn(async cx => this.fileAction(full, on, cx, { force: true })), t))
      .when(Boolean(on), el => el.child(this.mfItem(path, "saveas", "다른 위치로 받기…", cx => cx.spawn(async cx => this.fileAction(full, on, cx, { ask: true })), t)))
      .when(Boolean(rec) || !on, el => el.child(this.mfItem(path, "reveal", "폴더에서 보기", cx => cx.spawn(async () => { try { await mfRevealLocal(on ? rec.local : full); } catch (_e) { /* 탐색기가 안 떠도 그만 */ } }), t)))
      .when(Boolean(rec), el => el.child(this.mfItem(path, "follow", rec?.follow === false ? "따라가기 켜기" : "따라가기 끄기",
        () => mfRemember(on, full, { ...rec, follow: rec.follow === false, changedAt: Date.now() }), t)))
      .child(this.mfItem(path, "preview", "글자 미리보기", cx => this.show(path, cx), t))
      .child(this.mfItem(path, "copy", "전체 경로 복사", cx => this.mfCopy(full, cx), t))
      .when(!on, el => el.child(this.mfItem(path, "click", preview ? "클릭하면 열기로" : "클릭하면 미리보기로", () => setShared(MF_CLICK_PREVIEW, !preview), t)));
  }
  // ---- [herdr-custom my-files] 끝 ----

