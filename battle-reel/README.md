# AIバトル動画 自動編集

生成AIで作ったクリップを入れると、テロップ・HPバー・スロー・画面揺れ・フラッシュ・BGM・効果音入りの縦長リール（1080×1920 / 30fps）を自動で書き出します。

必要なもの: Python 3 と ffmpeg（6.x 推奨）

## 使い方

```bash
cd battle-reel
python3 make_placeholders.py configs/salamence_vs_roaring_moon.json   # 足りない素材を仮で作る
python3 make_reel.py configs/salamence_vs_roaring_moon.json --preview # 半分の解像度で確認
python3 make_reel.py configs/salamence_vs_roaring_moon.json           # 本番の書き出し
```

出力先: `output/`

## 素材の置き場所

| 置き場所 | 中身 |
|---|---|
| `clips/salamence/01.mp4` 〜 `05.mp4` | 場面①〜⑤のクリップ。画像（.png/.jpg）でも可（静止画として使う） |
| `assets/bgm.wav` | BGM（ループして全体に流れ、最後にフェードアウト） |
| `assets/se/*.wav` | 効果音（thunder / roar / whoosh / impact / kiin） |

仮素材と同じファイル名で本物に置き換えるだけで差し替わります。形式は mp3 なども可ですが、その場合は設定ファイルのファイル名も変えてください。
クリップは縦でも横でも、解像度が違っても大丈夫です（中央を切り抜いて 9:16 にします）。

## 設定ファイルの書き方（場面ごと）

```jsonc
{
  "name": "激突",
  "clip": "clips/salamence/04.mp4",
  "clip_start": 0,                 // 元クリップの何秒目から使うか
  "duration": 6,                   // この場面の長さ（秒）
  "push_in": true,                 // ゆっくりズームイン
  "slowmo": { "at": 2.0, "length": 2.0, "speed": 0.3 },  // 2秒目から2秒間を0.3倍速
  "telops": [ { "text": "げきりん", "style": "move", "color": "#ffffff", "at": 0.3, "until": 5.6 } ],
  "sounds": [ { "file": "assets/se/impact.wav", "at": 2.0, "volume": 1.2 } ],
  "shakes": [ { "at": 2.0, "length": 0.9, "strength": 42 } ],
  "flashes": [ { "at": 2.0, "length": 0.4 } ],   // "hold": true で白くなったまま
  "hp": [ { "side": "left", "at": 2.2, "to": 35 } ] // 左のHPを35%まで減らす
}
```

- 時間（`at` / `until`）は、すべて**その場面の頭からの秒数**です。
- テロップの `style`: `title`（上の大見出し）/ `sub`（その下）/ `move`（技名）/ `ending`（中央）/ `small`（中央の下）。`size` で文字の大きさ、`y` で位置を上書きできます。長い文は画面幅に収まるよう自動で小さくなります。
- 画像の場面では `"crop": [x, y, 幅, 高さ]` で絵の一部だけ使えます。`"fit": "blur"` にすると、絵全体を見せて上下の余白をぼかした同じ絵で埋めます（横長の絵向け）。
- `"camera": {"zoom": [始め, 終わり], "x": [始め, 終わり], "y": [始め, 終わり]}` でカメラのズームとパン（x/y は 0=左・上 〜 1=右・下）。`"punches"` で衝撃ズーム、`"bob"` でゆらぎ、`"speedlines"` で集中線が入ります。
- `"credit"` に書いた文は、画面の下に小さく常に表示されます（ファン作品の注意書き用）。
- 絵文字はフォントの都合で表示できません。絵文字は CapCut やキャプションで足してください。
- スローの区間では、元映像を `length × speed` 秒ぶん使います（上の例では0.6秒）。元クリップが足りない場合は最後のコマで止まります。
- フォントは自動で探します（Mac: ヒラギノ、Windows: 游ゴシック/メイリオ）。変えたいときは `"font": "フォントのパス"` を書いてください。

## 次の対戦カードを作るとき

`configs/salamence_vs_roaring_moon.json` をコピーして、クリップのフォルダ・テロップ・HPの名前を書き換えるだけです。

## 注意

既存キャラを使ったファン動画は、権利者の判断で削除されることがあります。「ファンメイド・非公式・AI生成」と明記し、収益化はしないでください。BGMや効果音は使用許可のある素材を使ってください。
