# 手のひら迷路　作業メモ（つぎに 続ける人へ）

## 12/23 面の見直し（ver 1.1）
- やったこと：100面を 自動操作で 調べ直し → 19面を 作り直し（48・59・64・66・69・70・72・75・78・79・80・84・90・93・94・96・97・98・100）。
  調べた結果・理由・残りの 候補は `docs/stages-audit.md`、仕様は `docs/spec.md` 6.7。
- 道具（`tools/`）：
  - `python3 tools/stagebot.py audit` … 全部の面を 玉ごとに（ふつう／ジャンプなし／点数なし）ためして `/tmp/meiro-audit.json`（約3〜10分）
  - `python3 tools/stagebot.py try cand.json [面…]` … 作りかけの面（`[{no, map, avoid?, balls?, nolook?}]`）を stages.js を 変えずに ためす。1面 10〜20秒
  - `python3 tools/stagebot.py nos 64 66` … 今の stages.js の その面だけ
  - `tools/redesign_v2.py` … 作り直した面の データ（名前・ひとこと・地図）と `avoid`（この玉は このマスを 通らない＝ねらいの道）。`tests/test_stages.py`（ROUTE）と `tests/test_redesign.py` が 読む
  - `python3 tools/contact_sheet.py <前の stages.js> shots/review` … 前／後の 絵（`shots/` は git に 入れない）
- 面を 直す 手順：① cand.json に 地図 → `stagebot.py try` で 4つの玉を ためす（j＝ふつう／nj＝ジャンプなし／d＝点数なし）→ ② `tools/redesign_v2.py` と `js/stages.js` に 入れる（目標＝いちばん速い玉の 自動×1.6）
  → ③ `js/stages.js` の `MEIRO_STAGES_REV`：`rev` を 上げて `redone` に `3: [面]` を 足す（2 の 行は 消さない）→ ④ `tests/test_redesign.py` の WANT・`tests/test_v1.py` の HINT_EXP（ひとことに 上下左右が あれば）→ ⑤ 全部の `tests/test_*.py`。
- 自動操作の くせ（面を 作るとき）：
  - 曲がり角ごとに 止まりぎみ。バネは 助走が 足りないと ずっと 待つ（70面は バネの 前に 同じ向きの 矢印）。「進めない」＝落ちるのを 先読みして 待ち続けた。
  - 道すじ探しは 風・磁石（鉄の 引く磁石 以外）・すべる床を 知らない＝短い道を 選ぶ。分かれ道の面は `avoid` で 玉ごとの 道を 教える。
  - ジャンプは「助走1マス＋ふみきり1マス＋穴1つ（51面からは 2つ・氷は 4つ）」だけ。穴を 2列に すると とびこさない。
  - 開閉床の 市松（T と t を 交互）・羽根の すぐ横の 細い道は 解けなかった（79面の 案で ためした）。
  - ピストン・送風機の 向きは「下・上・右・左の 順で 最初の 床」。はしの 列（0 列・6 列）に 置くなら 上下を かべに。
- 記録の とり直し：`js/game.js` の `migrateRev`（`meiro.save.rev`・古い記録 `meiro.save.r1`・知らせ `meiro.notice`）。今日の1回の 表（`js/daily.js`）は 変えていない（48・59面の 組は 作り直した面でも 自動クリアできる）。
- 残り（`docs/stages-audit.md` 5章）：60・89・43面／素の面の 見た目（32・35・38・44・49・52・55・62・85・95）／65・73・92・68・83・88・99面は 自動では 木（と ゴム）だけ／目標タイムは 自動×1.6 の 仮置き（実機で 調整。97面 50秒・69面 38秒は 長め）／6.2〜6.6 の まとめの 数（バランス表）は 見直す前の まま。
- 実機で 見てほしい面：100（左右の 道の むずかしさの つりあい）・94（木の玉は 向かい風を ジャンプで）・66（ピストンに 押されて すべる）・70（矢印 → バネの 勢い）・97／69（迷路の 長さ）。
- テストの ゆれ（12/23）：`test_play` T3・T8（3面を ドラッグ＋タップで ジャンプ）・`test_tutorial` U4・`test_music_tilt` K1 は 本物の時間で 動かすので、CPU が こんでいると（ほかの作業と 2コアを 分けあう）落ちることが ある。作り直す前の HEAD でも 同じ（別の作業ツリーで 3回 ためして 3回とも T3・T8 が NG）。面や ゲームの 変更とは 関係なし。こんでいない時に もう一度 回す（最後は test_play 6回目・test_tutorial 2回目で 全部 OK）。
- 全部の確かめ（最後の ビルド）：test_stages 15・test_redesign 13・test_v1 15・test_bugs 21・test_balls 21・test_gimmicks 19・test_tutorial 26・test_daily 24・test_feel 21・test_music_tilt 22・test_play 18・test_kyuppo_kit ぜんぶ OK。
