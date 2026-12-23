# 手のひら迷路

木の箱を傾けて、顔つきの玉をゴールの穴へ。スマホで遊べるブラウザゲーム（ver 1.2）。

- 遊ぶ：`index.html` をブラウザで開く（静的なファイルだけ・外部への通信なし。音楽は http(s) で開いたときだけ鳴る：例 `python3 -m http.server`）
- 公開予定：https://kenji111w-tech.github.io/tenohira-meiro/ （GitHub Pages：main / root）
- 仕様とテスト用のチェックリスト：[docs/spec.md](docs/spec.md)
- 確かめ：`python3 tests/test_play.py`・`python3 tests/test_music_tilt.py`・`python3 tests/test_stages.py`（Playwright）
- 今日の1回（タイトル）：日本時間の日付で 面と玉が 決まる（js/daily.js の表＝自動操作でクリアできた組だけ・4〜60面）。1日1回（始めたら その日は おしまい）・記録は `meiro.daily`（面の記録 meiro.save には 入れない）。結果とクリアの「画像で保存」は js/kyu-daily.js（ゲームの中だけで完結。共有できれば 共有・できなければ ダウンロード）。確かめ：`python3 tests/test_daily.py`
- 面の見直し その2（12/23・ver 1.2）：21面を 作り直し（`docs/stages-audit.md` 7章・`docs/spec.md` 6.8）。面の データは `tools/redesign_v3.py` → `python3 tools/apply_redesign.py` で `js/stages.js` へ、確かめ `python3 tests/test_redesign2.py`、絵 `python3 tools/contact_sheet.py <前の stages.js> shots/review2 3`
- 面の見直し（12/23・ver 1.1）：調べた結果は [docs/stages-audit.md](docs/stages-audit.md)。面を 玉ごとに 自動操作で ためす `python3 tools/stagebot.py audit|nos 64 66|try cand.json`、確かめ `python3 tests/test_redesign.py`、前／後の 絵 `python3 tools/contact_sheet.py <前の stages.js> shots/review`
- 見本の絵：`python3 tests/make_mock.py <出力先>`（`index.html?look=1|2|3` で見た目の案を切りかえ）

操作：本体を傾ける（設定で「なぞる」も）・タップ＝ジャンプ（ブレーキはなし。止まるときは反対に傾ける）。PC はドラッグ／矢印キー・スペース。
