"""Windows 기본 mod 원본 → 'macOS 판처럼' 바꾼 원본 (macOS 가 없는 PC 에서 macOS 대안 패치를 시험하려고, 0.35.0).

macOS 앱 0.1.21(기본 mod 2026-12-16 판)이 Windows 판과 다르다고 보고된 곳(2026-12-21, macOS 사용자 PC 실측 보고)만
그대로 흉내 낸다. 진짜 macOS 원본은 아니다 — 보고에 없는 차이는 못 잡는다. 진짜 원본이 있으면 그것을 fixtures 에 넣는다.

  python make_mac_like_fixture.py <Windows 판 fixture 폴더> <만들 폴더>
  예: python make_mac_like_fixture.py fixtures/windows-0.1.21 fixtures/macos-like-0.1.21
바꿀 곳을 못 찾으면(Windows 원본이 바뀌면) 멈춘다 — 흉내가 어긋난 채 시험이 통과하지 않게.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASES = ("agents", "spaces", "files", "tabs")


def sub(src: str, old: str, new: str, label: str) -> str:
    if src.count(old) != 1:
        sys.exit("macOS 흉내: %s 를 못 찾음(%d번): %s" % (label, src.count(old), old[:80]))
    return src.replace(old, new)


def resub(src: str, pattern: str, new: str, label: str, count: int = 1) -> str:
    out, n = re.subn(pattern, new, src, flags=re.S)
    if n < count:
        sys.exit("macOS 흉내: %s 를 못 찾음: %s" % (label, pattern[:80]))
    return out


def agents(src: str) -> str:
    # leadPanes·labels 대신 lead(tab)·title(tab, l)
    src = resub(src, r"function leadPanes\(all\) \{.*?\n\}\n", "", "leadPanes 정의")
    src = resub(src, r"    const leads = leadPanes\(panes\(\)\);\n(    const tabs = [^\n]*\n).*?    const label = \(a\) => labels\.get\(a\.address\);\n",
                r"\1    const lead = (tab) => panes().find((p) => p.tab === tab.id && p.program?.agent) ?? panes().find((p) => p.tab === tab.id);\n"
                r"    const label = (a) => {\n      const tab = tabs.get(a.tab);\n"
                r'      return tab ? title(tab, lead(tab)) : a.title || a.program?.name || "";\n    };\n', "labels 묶음")
    # nested 로 거르는 줄 없음 — 그 자리에 this.hold(list);
    src = resub(src, r"    const nested = new Set\([^\n]*\n    list = list\.filter\(\(a\) => a\.pinned \|\| !nested\.has\(a\.address\)\);\n",
                "    this.hold(list);\n", "nested 거르기")
    return sub(src, "  render(", "  hold(_list) {}\n\n  render(", "render 앞")


def spaces(src: str) -> str:
    src = sub(src, 'import { v_flex, h_flex, ScrollHandle } from "gpui-base";', 'import { v_flex, h_flex } from "gpui-base";', "ScrollHandle import")
    src = resub(src, r"\n[^\n]*this\.scroll = ScrollHandle\.new\(\);[^\n]*", "", "ScrollHandle.new")
    src = resub(src, r"\n[^\n]*this\.scroll\.scroll_to_item\(this\.activeAt\);\n", "\n", "scroll_to_item")
    src = resub(src, r"    if \(!remote\.length\) \{\n      if \(loading\(null\) && !rows\.length\) return \[loadingRow\(null\)\];\n.*?      return rows\.map\(draw\);\n    \}\n",
                "    if (!remote.length) return loading(null) && !rows.length ? [loadingRow(null)] : rows.map(draw);\n", "loading 줄")
    src = resub(src, r"(    const on = w\.active;\n)(    const fromIndex[^\n]*\n)(    const colors[^\n]*\n)", r"\1\3\2", "colors 순서")
    src = resub(src, r"\.child\(spaceAvatar\(w\.name\)\)", '.child([...w.name][0]?.toUpperCase() ?? "?")', "spaceAvatar")
    src = sub(src, ".child(div().flex_initial().min_w(SIDE_MIN).truncate().text_color(t.foreground).child(w.name))",
              ".child(div().flex_shrink(0).max_w(150).truncate().text_color(t.foreground).child(w.name))", "이름 줄")
    src = resub(src, r'\.child\(v_flex\(\)\.flex_1\(\)\.min_h\(0\)\.px\(collapsed \? 0 : 8\)\.pb\(14\)\.overflow_y_scrollbar\(\)\.mode\("always"\)\.track_scroll\(this\.scroll\)\n[^\n]*\n[^\n]*on_size_change[^\n]*\n',
                '.child(v_flex().flex_1().min_h(0).px(8).pb(14).overflow_y_scrollbar().mode("always")\n', "목록 칸")
    return src


def files(src: str) -> str:
    src = resub(src, r"\nconst under = [^\n]*\n", "\n", "under 정의")
    src = sub(src, "under(root, entry.slice(3))", "`${root}/${entry.slice(3)}`", "under 부름(git)")
    src = resub(src, r"under\(([\w.]+), ([^()]+?)\)", r"`${\1}/${\2}`", "under 부름", count=3)
    return sub(src, '.child((bare ? div().font_medium() : div().font_semibold()).child("Files"))', '.child(div().font_semibold().child("Files"))', "제목")


def tabs(src: str) -> str:
    # lead 변수 없이 이름을 짓는 옛 꼴(0.34.0 의 첫 대안이 노린 원본) — lead 를 쓰는 패치는 여기서 TS2304 로 잡힌다
    m = re.search(r"      const lead = (panes\(\)\.find[^\n]*);\n      const program = lead\?\.program;\n      const name = label\(c, lead\);\n", src)
    if not m:
        sys.exit("macOS 흉내: tabs 이름 줄을 못 찾음")
    new = ("      const program = (%s)?.program;\n" % m.group(1)
           + '      const name = /^tb\\d+$/.test(c.name) ? program?.name ?? "Terminal" : c.name;\n')
    src = src[:m.start()] + new + src[m.end():]
    # macOS gpui-base 엔 ScrollHandle 이 없다 — 기본 tabs 도 그걸 안 쓴다(흉내: 아무것도 안 하는 손잡이)
    src = sub(src, 'import { h_flex, ScrollHandle } from "gpui-base";', 'import { h_flex } from "gpui-base";', "tabs ScrollHandle import")
    return sub(src, "this.scroll = ScrollHandle.new();", "this.scroll = { scroll_to_item() {} };", "tabs ScrollHandle.new")


def dts(src: str) -> str:
    src = resub(src, r"\n[^\n]*export function checking\(\)[^\n]*", "", "checking 선언")
    src = resub(src, r"export const ScrollHandle: [^\n]*", "", "ScrollHandle 값")
    return resub(src, r"export interface ScrollHandle extends", "interface ScrollHandleGone extends", "ScrollHandle 형")


def main(src_dir: str, out_dir: str) -> None:
    fix = {"agents": agents, "spaces": spaces, "files": files, "tabs": tabs}
    for b in BASES:
        path = os.path.join(src_dir, "mods", b, "main.js")
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read().replace("\r\n", "\n")
        os.makedirs(os.path.join(out_dir, "mods", b), exist_ok=True)
        with open(os.path.join(out_dir, "mods", b, "main.js"), "w", encoding="utf-8", newline="\n") as f:
            f.write(fix[b](text))
    with open(os.path.join(src_dir, "mods", "tabs", "gpui-kit.d.ts"), encoding="utf-8") as f:
        d = dts(f.read())
    with open(os.path.join(out_dir, "mods", "tabs", "gpui-kit.d.ts"), "w", encoding="utf-8", newline="\n") as f:
        f.write(d)
    with open(os.path.join(out_dir, "platform.txt"), "w", encoding="utf-8") as f:
        f.write("macos\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
