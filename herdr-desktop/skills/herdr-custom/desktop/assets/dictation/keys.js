// 단축키 읽기·바꾸기 (keys.json 의 global 절)
import { appHome, keys, readTextFile, writeTextFile } from "herdr";

export const ACTION = "dictation.toggle";
const MODIFIERS = ["ctrl", "alt", "shift", "cmd"];
const MODIFIER_KEYS = new Set(["control", "ctrl", "alt", "shift", "platform", "cmd", "win", "super", "function", "fn", "capslock"]);
const FUNCTION_KEY_RE = /^f([1-9]|1[0-9]|2[0-4])$/;

/** 누른 키 → keys.json 표기. 보조 키만 눌렀으면 null */
export function chordOf(event) {
  const key = String(event.key ?? "").toLowerCase();
  if (!key || MODIFIER_KEYS.has(key)) return null;
  const m = event.modifiers ?? {};
  const held = { ctrl: m.control, alt: m.alt, shift: m.shift, cmd: m.platform };
  return [...MODIFIERS.filter((name) => held[name]), key].join("-");
}

const parts = (chord) => {
  const names = MODIFIERS.filter((m) => new RegExp(`(^|-)${m}-`).test(chord));
  return [...names, chord.replace(/^((ctrl|alt|shift|cmd)-)+/, "")].join("-");
};

/** 쓸 수 없는 키면 까닭, 쓸 수 있으면 null */
export function chordProblem(chord, bindings) {
  const key = chord.replace(/^((ctrl|alt|shift|cmd)-)+/, "");
  const held = MODIFIERS.filter((m) => parts(chord).split("-").includes(m) && m !== key);
  const isFunctionKey = FUNCTION_KEY_RE.test(key);
  if (!isFunctionKey && !held.some((m) => m !== "shift")) return "Ctrl·Alt 를 같이 누르거나 F1~F24 를 쓰세요";
  if (held.length === 1 && held[0] === "ctrl" && /^[a-z\[]$/.test(key)) return "Ctrl+글자 하나는 터미널 프로그램이 쓰는 키입니다";
  const used = bindings.find((b) => parts(b.keys) === parts(chord) && b.action !== ACTION);
  return used ? `이미 쓰는 키입니다 (${typeof used.action === "string" ? used.action : "다른 동작"})` : null;
}

export function keyLabel(chord) {
  return chord ? chord.replace(/(ctrl|alt|shift|cmd)-/g, (_, m) => m[0].toUpperCase() + m.slice(1) + "+").replace(/[^+]+$/, (k) => k.toUpperCase()) : "없음";
}

export function currentChord() {
  return keys().find((b) => b.action === ACTION)?.keys ?? null;
}

export function withChord(config, chord) {
  const kept = Object.entries(config.global ?? {}).filter(([, action]) => action !== ACTION);
  return { ...config, global: { ...Object.fromEntries(kept), [chord]: ACTION } };
}

export async function saveChord(chord) {
  const path = `${appHome()}/keys.json`;
  const before = await readTextFile(path);
  if (!before) throw new Error("keys.json 을 읽지 못했습니다");
  await writeTextFile(path, JSON.stringify(withChord(JSON.parse(before), chord), null, 2) + "\n", before);
}
