# 手のひら迷路　作業メモ（つぎに 続ける人へ）

## 12/23 面の見直し その2（ver 1.2）← いちばん 新しい
- やったこと：ver 1.1 の 残りを 直して **21面を 作り直し**（24・32・35・38・43・44・49・52・55・60・62・65・68・73・83・85・88・89・92・95・99）。90面は 地図は そのまま（木の玉の 道の 指定だけ）。
  理由・前後の 数・残りは `docs/stages-audit.md` 7章、仕様は `docs/spec.md` 6.8（6.2〜6.6 の 表も 書きなおした）。
- 結果（自動操作・31〜100面）：解けた／苦手／最速＝木 68／2／14・鉄 63／7／18・氷 48／2／27・ゴム 39／1／11。1玉だけの面は 34・36・40 だけ。ジャンプが主役の面は 60・75・89。
- 道具（その2で 足した もの）：
  - `tools/redesign_v3.py` … その2の 面の データ（名前・ひとこと・地図・`idea`＝形の 考え・`avoid`）。**面を 直すときは ここを 書きかえる**
  - `python3 tools/apply_redesign.py` … redesign_v3.py と 目標タイム（このファイルの `TARGET`）を `js/stages.js` に 入れる（何度 回しても 同じ）。`MEIRO_STAGES_REV` の 行も 書く
  - `python3 tools/redesign_v3.py > /tmp/c.json; python3 tools/stagebot.py try /tmp/c.json 65 68` … 入れる前に ためす（`"balls": ["wood","iron","ice","rubber"]` を 足すと 4つとも）
  - `python3 tools/contact_sheet.py <前の stages.js> shots/review2 3` … 前／後の 絵（3＝版）
  - `tests/test_redesign2.py`（S1〜S7）。`tests/test_redesign.py` は ver 1.1 の 19面＋古い記録（版なし）の とり直し。`tests/test_stages.py` の ROUTE は v2・v3 の avoid を 両方 読む
- 面を もう一度 直す 手順：① redesign_v3.py の 地図 → stagebot try → ② apply_redesign.py の TARGET（いちばん速い玉 ×1.6）→ 実行 → ③ **もう 公開した面を 変えるなら** `tools/apply_redesign.py` の `MEIRO_STAGES_REV` の 行で `rev: 4`・`4: [変えた面]` を 足す（game.js の migrateRev は 版ごとに `meiro.save.r<rev-1>` へ 残す。テストは test_redesign の REVN・test_redesign2 の S1／S7 が 版 3 を 見ているので 直す）→ ④ ひとことに 上下左右が あれば `tests/test_v1.py` の HINT_EXP（今は 43面）→ ⑤ 全部の テスト。
- 作るときに 分かった こと（audit 7.1）：
  - 鉄・氷が 素の面で 解けなかったのは「助走 1マスの ジャンプの すぐ先が 穴」。着地の 先を 2マス 空けるか かべに する。
  - ジャンプの近道を なくす：穴を 2つ（51面から 3つ）続ける／着地を 穴か かべに／ふみきりの 手前を 1マスに。1列の 穴の 線は どこでも とびこせる。
  - 道すじ探しは 矢印を 横切る 手間が 3（木は 8）なので、鉄に 矢印の 近道を 通らせたいときは `avoid` で 回り道を ふさぐ（83：鉄は (4,7)(5,7)／92：ほかの玉は (3,7)）。
  - 風の 向かい風 4マスは 助走が あれば 木でも ぬけた（鉄の 見せ場に ならない）。鉄を 最速に できたのは 矢印の 近道だけ。すべる床 2〜3マスで ゴムが 最速に なる。
  - 知らせ（面えらび）は 面が 9つ以上なら 短い形（game.js の renderSelect の 中）。
- 残り：氷が 最速 27面（自動の くせ。実機で 強すぎたら 素の面に すべる床を 少し）／34・36・40（1玉だけ）／目標タイムは 仮置き（長め：97・69・68・49・65・35）／実機で 見てほしい面は audit 7.3。
- 60面の 着地の 段は 1回目の push（31a88fa）の 数分後に 広げた（3列の どこから とんでも 着地できる。道すじ・タイムは ほぼ 同じなので 版は 3 の まま）。
- テストの 結果（最後の ビルド 4e5e54a。全部の テストファイルを 回した）：test_stages 15・test_redesign2 12・test_redesign 13・test_v1 15（KYUPPO_KIT=off でも）・test_bugs 21・test_balls 21・test_gimmicks 19・test_tutorial 26・test_daily 24・test_feel 21・test_music_tilt 22・test_play 18・test_kyuppo_kit ぜんぶ OK。
  ゆれ（本物の時間で 動かす テスト。ほかの作業で load average 10〜16 の 間は 落ちた → こんでいない時に 1つずつ 回し直して OK）：`test_play` T3・T8（4回 NG → 5回目 OK）・`test_tutorial` U4（4回 NG → 5回目 OK）・`test_music_tilt` K1（2回目 OK）・`test_bugs` X1（クリックの 2秒 待ちが 切れた。3回目 OK）。どれも 作り直した面とは 関係なし（3面・1面・保存データ）。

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

## 磨き（KYUPPO WORKS 設定書 v1・顔だけ・2026-12-24）
- 玉の 顔（目・はな・口・ほっぺ）を 共通リグ `js/kyuppo-rig.js`（brand の 写し）に：`js/look.js` の `rigFace`。目と目の はば＝半径の ±0.32・線は 1.1px より 細くしない・半径 22px 未満は おまけ（汗・キラキラ・！）なし。リグが 読めない ときは 前の 顔
- 表情：ふだん normal（まばたき＝blink）・ゴール happy・とぶ excited・落ちる surprised（`MeiroLook.RIG_MOOD`）。体・頭の しるし・玉の 材料・ツヤは そのまま
- 曲（js/music.js・audio/）・遊び・面は 変えない。写真：`shots/polish/`（`python3 tools/polish/shots.py`：前後 4場面＋contact_sheet.png＋faces_before/after.png）。テスト：全部＋ test_polish（新）
