"""tools/redesign_v3.py の 面（名前・ひとこと・地図・jumpMain）と 目標タイムを js/stages.js に 入れる（何度 回しても 同じ結果）。
使い方:  python3 tools/apply_redesign.py          （TARGET＝いちばん速い玉の 自動 ×1.6。tools/stagebot.py try の 結果から 手で 書く）"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from redesign_v3 import R
TARGET = {24: 16, 32: 26, 35: 34, 38: 31, 43: 26, 44: 30, 49: 36, 52: 32, 55: 23, 60: 12, 62: 25, 65: 36, 68: 37, 73: 31, 83: 21, 85: 27, 88: 23, 89: 13, 92: 32, 95: 29, 99: 18}
MARK = "   // 12/23 作り直し その2（ver 1.2）"
p = os.path.join(os.path.dirname(HERE), "js", "stages.js")
s = open(p, encoding="utf-8").read()
for c in R:
    no = c["no"]
    a = s.index(f"    no: {no}, name: ")
    b = s.index("\n  },", a)
    blk = s[a:b]
    head = blk.split("\n")[0]
    head = head.split("   //")[0].rstrip()
    head = re.sub(r"name: '[^']*'", "name: '%s'" % c["name"], head)
    head = re.sub(r"target: \d+", "target: %d" % TARGET[no], head)
    if c.get("jumpMain") and "jumpMain" not in head: head = head.rstrip(",") + ", jumpMain: true,"
    new = head + MARK + "\n" + "    hint: '%s',\n" % c["hint"] + "    map: [\n" + "".join("      '%s',\n" % r for r in c["map"]) + "    ],"
    s = s[:a] + new + s[b:]
nos = sorted(c["no"] for c in R)
s = re.sub(r"window\.MEIRO_STAGES_REV = \{[^\n]*", "window.MEIRO_STAGES_REV = { rev: 3, redone: { 2: [48, 59, 64, 66, 69, 70, 72, 75, 78, 79, 80, 84, 90, 93, 94, 96, 97, 98, 100], 3: [%s] } };" % ", ".join(map(str, nos)), s)
open(p, "w", encoding="utf-8").write(s)
print("入れた面", nos)
