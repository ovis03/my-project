#!/usr/bin/env python3
"""AIバトル動画 自動編集スクリプト

設定ファイル(JSON)に書いた場面・テロップ・効果音・HPバーの通りに、
生成AIで作ったクリップを縦長リール(1080x1920)に自動編集します。

使い方:
    python3 make_reel.py configs/salamence_vs_roaring_moon.json
    python3 make_reel.py configs/salamence_vs_roaring_moon.json --preview   # 半分の解像度で高速確認

必要なもの: ffmpeg (6.x 推奨)
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FPS = 30
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

FONT_CANDIDATES = [
    # macOS
    "/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    # Windows
    "C:/Windows/Fonts/YuGothB.ttc",
    "C:/Windows/Fonts/meiryob.ttc",
    "C:/Windows/Fonts/meiryo.ttc",
    # Linux
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]

# テロップの見た目 (1080x1920 基準。--preview では自動で縮小)
STYLES = {
    "title":  {"size": 120, "y": "h*0.13"},
    "sub":    {"size": 82,  "y": "h*0.13+165"},
    "move":   {"size": 112, "y": "h*0.70"},
    "ending": {"size": 124, "y": "(h-text_h)/2-40"},
    "small":  {"size": 64,  "y": "h/2+110"},
}


def die(msg):
    print(f"エラー: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd):
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError:
        die("ffmpeg の実行に失敗しました。上のメッセージを確認してください。")


def esc_path(p):
    """filtergraph 内で使うパスのエスケープ (Windows の C: 対策を含む)"""
    s = str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    return f"'{s}'"


def find_font(cfg_font, base):
    if cfg_font:
        p = Path(cfg_font)
        if not p.is_absolute():
            p = base / p
        if p.exists():
            return p
        die(f"設定の font が見つかりません: {p}")
    for c in FONT_CANDIDATES:
        if Path(c).exists():
            return Path(c)
    if shutil.which("fc-match"):
        out = subprocess.run(["fc-match", ":lang=ja", "-f", "%{file}"],
                             capture_output=True, text=True).stdout.strip()
        if out and Path(out).exists():
            return Path(out)
    die("日本語フォントが見つかりません。設定ファイルの \"font\" にフォントのパスを書いてください。")


def resolve(base, rel, what):
    p = Path(rel)
    if not p.is_absolute():
        p = base / p
    if not p.exists():
        die(f"{what}が見つかりません: {p}")
    return p


def fit_size(text, size, W):
    """テロップが画面幅の90%に収まるよう文字サイズを小さくする（全角=1文字, 半角=0.55文字で概算）"""
    longest = max(text.split("\n"), key=len)
    em = sum(0.55 if ord(c) < 0x2000 else 1.0 for c in longest) + 0.3
    return max(10, min(size, int(W * 0.90 / em)))


def make_speedlines(path, W, H, phase):
    """中心から放射状に伸びる白い集中線（透過PNG）を ffmpeg だけで描く"""
    ang = "atan2(Y-H/2,X-W/2)"
    rad = "hypot(X-W/2,Y-H/2)/hypot(W/2,H/2)"
    alpha = (f"235*gt(sin({ang}*61+{phase})*sin({ang}*23+{phase * 3}),0.45)"
             f"*clip(({rad}-0.42)/0.35,0,1)")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", f"color=black@0:s={W}x{H},format=rgba",
         "-vf", f"geq=r=255:g=255:b=255:a='{alpha}'", "-frames:v", "1", str(path)])


# ---------------------------------------------------------------- 場面ごとの書き出し

def render_scene(i, scene, base, tmp, W, H):
    dur = float(scene["duration"])
    src = resolve(base, scene["clip"], f"場面{i + 1}のクリップ")
    start = float(scene.get("clip_start", 0))
    is_image = src.suffix.lower() in IMAGE_EXTS

    inp = ["-i", str(src)]
    if is_image:
        inp = ["-loop", "1", "-t", str(start + dur + 1), "-i", str(src)]

    pad = f"tpad=stop_mode=clone:stop_duration={dur + 1}"
    head = f"[0:v]trim=start={start},setpts=PTS-STARTPTS"
    if scene.get("crop"):  # 元画像の一部だけ使う [x, y, 幅, 高さ]（元のピクセル単位）
        cx, cy, cw, ch = (int(v) for v in scene["crop"])
        head += f",crop={cw}:{ch}:{cx}:{cy}"
    if scene.get("fit") == "blur":  # 全体を見せて、余白はぼかした同じ絵で埋める
        head += (f",split[ba][bb];"
                 f"[ba]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                 f"boxblur=24:2,eq=brightness=-0.18[bg];"
                 f"[bb]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
                 f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={FPS},{pad}")
    else:                           # 画面いっぱいに切り抜く
        head += (f",scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                 f"setsar=1,fps={FPS},{pad}")

    slow = scene.get("slowmo")
    if slow:
        a = float(slow["at"])
        sp = float(slow.get("speed", 0.3))
        src_len = float(slow["length"]) * sp  # スロー区間で消費する元映像の長さ
        fc = (f"{head},split=3[v1][v2][v3];"
              f"[v1]trim=0:{a},setpts=PTS-STARTPTS[p1];"
              f"[v2]trim={a}:{a + src_len},setpts=(PTS-STARTPTS)/{sp},framerate=fps={FPS}[p2];"
              f"[v3]trim=start={a + src_len},setpts=PTS-STARTPTS[p3];"
              f"[p1][p2][p3]concat=n=3:v=1:a=0,fps={FPS}[c];[c]")
    else:
        fc = f"{head}[c];[c]"

    tail = []
    cam = dict(scene.get("camera") or {})
    if scene.get("push_in") and "zoom" not in cam:
        cam["zoom"] = [1, 1 + float(scene.get("push_in_amount", 0.12))]
    punches, bob = scene.get("punches", []), float(scene.get("bob", 0))
    if cam or punches or bob:
        # カメラワーク: ズーム・パン（x/y は 0=左/上 〜 1=右/下 の注目位置）・衝撃ズーム・揺らぎ
        frames = max(1, int(dur * FPS))
        z0, z1 = cam.get("zoom", [1, 1])
        x0, x1 = cam.get("x", [0.5, 0.5])
        y0, y1 = cam.get("y", [0.5, 0.5])
        p = f"min(1,on/{frames})"
        e = f"(3*{p}*{p}-2*{p}*{p}*{p})" if cam.get("ease", True) else p
        tt = f"(on/{FPS})"
        extra = "".join(
            f"+{float(pu.get('amount', 0.08))}*between({tt},{pu['at']},{pu['at'] + pu.get('length', 0.3)})"
            f"*(1-({tt}-{pu['at']})/{pu.get('length', 0.3)})" for pu in punches)
        if bob:
            extra += f"+{bob}*sin(2*PI*0.9*{tt})"
        z = f"max(1,{z0}+({z1}-{z0})*{e}{extra})"
        x = f"(iw-iw/zoom)*({x0}+({x1}-{x0})*{e})"
        y = f"(ih-ih/zoom)*({y0}+({y1}-{y0})*{e})"
        # 2倍に拡大してから動かすと、ズーム中のガタつきが減る
        tail.append(f"scale={W * 2}:{H * 2}")
        tail.append(f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={W}x{H}:fps={FPS}")
    tail.append(f"trim=0:{dur},setpts=PTS-STARTPTS,format=yuv420p[out]")
    fc += ",".join(tail)

    out = tmp / f"scene_{i:02d}.mp4"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inp,
         "-filter_complex", fc, "-map", "[out]", "-an", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", str(out)])
    return out


# ---------------------------------------------------------------- HPバー

def hp_segments(events, total):
    """HPの推移を (開始, 終了, 値) の区間に変換。減るときは0.4秒かけて8段階で減らす"""
    segs, t, val = [], 0.0, 100.0
    for ev in sorted(events, key=lambda e: e["t"]):
        if ev["t"] > t:
            segs.append((t, ev["t"], val))
        steps, length = 8, 0.4
        target = max(0.0, min(100.0, float(ev["to"])))
        for k in range(1, steps + 1):
            s = ev["t"] + length * (k - 1) / steps
            e = ev["t"] + length * k / steps
            segs.append((s, e, val + (target - val) * k / steps))
        t, val = ev["t"] + length, target
    segs.append((t, total, val))
    return segs


def hp_filters(cfg, starts, total, W, H, font, k):
    hp = cfg.get("hp")
    if not hp:
        return []
    s0 = starts[hp.get("start_scene", 1) - 1]
    end_scene = hp.get("end_scene", len(starts))
    s1 = starts[end_scene] if end_scene < len(starts) else total
    show = f"between(t,{s0},{s1})"

    bw, bh, margin, y = int(W * 0.40), int(36 * k), int(60 * k), int(100 * k)
    fs = int(40 * k)
    events = {"left": [], "right": []}
    for i, sc in enumerate(cfg["scenes"]):
        for ev in sc.get("hp", []):
            events[ev["side"]].append({"t": starts[i] + float(ev["at"]), "to": ev["to"]})

    f = []
    for side in ("left", "right"):
        info = hp.get(side, {})
        color = info.get("color", "#2f7de1" if side == "left" else "#d6303a")
        color = color.replace("#", "0x")
        x0 = margin if side == "left" else W - margin - bw
        # 枠と背景
        f.append(f"drawbox=x={x0 - 4}:y={y - 4}:w={bw + 8}:h={bh + 8}:color=white:t=fill:enable='{show}'")
        f.append(f"drawbox=x={x0}:y={y}:w={bw}:h={bh}:color=0x222222:t=fill:enable='{show}'")
        for (a, b, v) in hp_segments(events[side], total):
            a, b = max(a, s0), min(b, s1)
            w = int(bw * v / 100)
            if b <= a or w <= 0:
                continue
            x = x0 if side == "left" else x0 + bw - w
            f.append(f"drawbox=x={x}:y={y}:w={w}:h={bh}:color={color}:t=fill:"
                     f"enable='between(t,{a:.3f},{b:.3f})'")
        if info.get("name"):
            tx = f"{x0}" if side == "left" else f"{x0 + bw}-text_w"
            f.append(f"drawtext=fontfile={esc_path(font)}:text='{info['name']}':expansion=none:"
                     f"fontsize={fs}:fontcolor=white:borderw={int(4 * k)}:bordercolor=black:"
                     f"x={tx}:y={y - fs - int(10 * k)}:enable='{show}'")
    return f


# ---------------------------------------------------------------- 全体の仕上げ

def main():
    ap = argparse.ArgumentParser(description="AIバトル動画 自動編集")
    ap.add_argument("config", help="設定ファイル (JSON)")
    ap.add_argument("--preview", action="store_true", help="半分の解像度で高速に書き出す")
    ap.add_argument("-o", "--output", help="出力ファイル (設定の output より優先)")
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        die("ffmpeg が見つかりません。先にインストールしてください。")

    cfg_path = Path(args.config).resolve()
    base = cfg_path.parent.parent if cfg_path.parent.name == "configs" else cfg_path.parent
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    scenes = cfg["scenes"]

    k = 0.5 if args.preview else 1.0
    W, H = int(1080 * k), int(1920 * k)
    font = find_font(cfg.get("font"), base)

    durs = [float(s["duration"]) for s in scenes]
    starts = [sum(durs[:i]) for i in range(len(durs))]
    total = sum(durs)

    out = Path(args.output) if args.output else base / cfg.get("output", "output/reel.mp4")
    if args.preview:
        out = out.with_name(out.stem + "_preview" + out.suffix)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        print(f"フォント: {font}")
        parts = []
        for i, sc in enumerate(scenes):
            print(f"[{i + 1}/{len(scenes)}] 場面「{sc.get('name', '')}」を書き出し中…")
            parts.append(render_scene(i, sc, base, tmp, W, H))
        (tmp / "list.txt").write_text("".join(f"file '{p}'\n" for p in parts))

        # ---- 映像エフェクト
        shake_x, shake_y, bright = [], [], []
        telops, speed = [], []
        for i, sc in enumerate(scenes):
            st = starts[i]
            for s in sc.get("shakes", []):
                a, L = st + float(s["at"]), float(s.get("length", 0.5))
                amp = float(s.get("strength", 30)) * k
                env = f"between(t,{a},{a + L})*(1-(t-{a})/{L})"
                shake_x.append(f"{amp}*sin(2*PI*17*t)*{env}")
                shake_y.append(f"{amp}*cos(2*PI*13*t)*{env}")
            for fl in sc.get("flashes", []):
                a, L = st + float(fl["at"]), float(fl.get("length", 0.3))
                if fl.get("hold"):  # 白くなってそのまま
                    bright.append(f"gte(t,{a})*min(1,(t-{a})/{L})")
                else:               # 一瞬白く光って戻る
                    bright.append(f"between(t,{a},{a + L})*(1-(t-{a})/{L})")
            for tp in sc.get("telops", []):
                telops.append((st, sc, tp))
            for sl in sc.get("speedlines", []):
                a = st + float(sl.get("at", 0))
                speed.append(f"between(t,{a},{a + float(sl.get('length', 1.0))})")

        vf = []
        if shake_x:
            sw = int(W * 1.08) // 2 * 2
            vf.append(f"scale={sw}:-2")
            vf.append(f"crop={W}:{H}:x='clip((iw-ow)/2+{'+'.join(shake_x)},0,iw-ow)':"
                      f"y='clip((ih-oh)/2+{'+'.join(shake_y)},0,ih-oh)'")
        if bright:
            b = f"min(1,{'+'.join(bright)})"
            vf.append(f"eq=brightness='{b}':saturation='1-{b}':eval=frame")
        pre, vf = vf, []
        vf += hp_filters(cfg, starts, total, W, H, font, k)

        for n, (st, sc, tp) in enumerate(telops):
            style = STYLES.get(tp.get("style", "move"), STYLES["move"])
            a = st + float(tp.get("at", 0))
            e = st + float(tp.get("until", sc["duration"]))
            tf = tmp / f"telop_{n}.txt"
            tf.write_text(tp["text"], encoding="utf-8")
            size = fit_size(tp["text"], int(tp.get("size", style["size"]) * k), W)
            color = tp.get("color", "white").replace("#", "0x")
            vf.append(
                f"drawtext=fontfile={esc_path(font)}:textfile={esc_path(tf)}:expansion=none:"
                f"fontsize={size}:fontcolor={color}:borderw={int(9 * k)}:bordercolor=black:"
                f"shadowx={int(6 * k)}:shadowy={int(6 * k)}:shadowcolor=black@0.6:"
                f"x=(w-text_w)/2:y={tp.get('y', style['y'])}:"
                f"alpha='min(1,(t-{a})/0.15)':enable='between(t,{a},{e})'")
        credit = cfg.get("credit")
        if credit:  # 画面下に常に出す注意書き（例: ファンメイド・非公式・AI生成）
            cf = tmp / "credit.txt"
            cf.write_text(credit, encoding="utf-8")
            vf.append(
                f"drawtext=fontfile={esc_path(font)}:textfile={esc_path(cf)}:expansion=none:"
                f"fontsize={fit_size(credit, int(34 * k), W)}:fontcolor=white@0.85:"
                f"borderw={int(3 * k)}:bordercolor=black@0.8:x=(w-text_w)/2:y=h-text_h-{int(70 * k)}")
        vf.append("format=yuv420p")
        sl_inputs = []
        if speed:  # 集中線（2パターンを2コマごとに切り替えてチラつかせる）
            for n, ph in enumerate((0.0, 1.7)):
                png = tmp / f"speed_{n}.png"
                make_speedlines(png, W, H, ph)
                sl_inputs += ["-loop", "1", "-i", str(png)]
            en = "+".join(speed)
            video_chain = (
                f"[0:v]{','.join(pre) or 'null'}[pre];[1:v]format=rgba[s0];[2:v]format=rgba[s1];"
                f"[pre][s0]overlay=enable='({en})*lt(mod(n,4),2)'[o1];"
                f"[o1][s1]overlay=enable='({en})*gte(mod(n,4),2)'," + ",".join(vf) + "[v]")
        else:
            video_chain = "[0:v]" + ",".join(pre + vf) + "[v]"

        # ---- 音声
        a_inputs, a_labels, a_filters = [], [], []
        idx = 1 + len(sl_inputs) // 4  # 集中線の入力数ぶんずらす
        bgm = cfg.get("bgm")
        if bgm and bgm.get("file"):
            p = resolve(base, bgm["file"], "BGM")
            a_inputs += ["-stream_loop", "-1", "-i", str(p)]
            fo = float(bgm.get("fade_out", 1.5))
            a_filters.append(f"[{idx}:a]atrim=0:{total},asetpts=PTS-STARTPTS,"
                             f"volume={bgm.get('volume', 0.6)},"
                             f"afade=t=out:st={max(0, total - fo)}:d={fo}[a{idx}]")
            a_labels.append(f"[a{idx}]")
            idx += 1
        for i, sc in enumerate(scenes):
            for snd in sc.get("sounds", []):
                p = resolve(base, snd["file"], f"場面{i + 1}の効果音")
                ms = int((starts[i] + float(snd.get("at", 0))) * 1000)
                a_inputs += ["-i", str(p)]
                a_filters.append(f"[{idx}:a]volume={snd.get('volume', 1.0)},"
                                 f"adelay={ms}|{ms}[a{idx}]")
                a_labels.append(f"[a{idx}]")
                idx += 1
        if a_labels:
            a_filters.append(f"{''.join(a_labels)}amix=inputs={len(a_labels)}:normalize=0:"
                             f"duration=longest,atrim=0:{total},alimiter=limit=0.9[aout]")
        else:
            a_inputs += ["-f", "lavfi", "-t", str(total), "-i", "anullsrc=r=48000:cl=stereo"]
            a_filters.append(f"[{idx}:a]anull[aout]")

        script = tmp / "filter.txt"
        script.write_text(";".join([video_chain] + a_filters), encoding="utf-8")

        print("仕上げ中（テロップ・エフェクト・音）…")
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), *sl_inputs, *a_inputs,
             "-filter_complex_script", str(script), "-map", "[v]", "-map", "[aout]",
             "-t", str(total), "-r", str(FPS),
             "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
             str(out)])

    print(f"完成: {out}（{total:.1f}秒, {W}x{H}）")


if __name__ == "__main__":
    main()
