#!/usr/bin/env python3
"""動作確認用の仮素材を作ります（本物のクリップ・効果音が来るまでの代わり）。

    python3 make_placeholders.py configs/salamence_vs_roaring_moon.json

- 設定ファイルにあるクリップのうち、まだ無いものだけを仮の動画で作ります
  （AI動画を想定して 720x1280 / 24fps / 5秒。中央に場面名と経過時間を表示）
- assets/ の BGM と効果音のうち、まだ無いものだけを合成音で作ります
すでにあるファイルは上書きしません。
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from make_reel import esc_path, find_font  # noqa: E402

COLORS = [("0x1d3b8a", "0xe25b2a"), ("0x2a0d3d", "0xb3122e"), ("0x0b2f6b", "0x5fc0ff"),
          ("0x3a0a12", "0x2f7de1"), ("0xffffff", "0xffe08a")]

SOUNDS = {
    "assets/bgm.wav": ("aevalsrc='0.5*sin(2*PI*55*t)*exp(-7*mod(t,0.5))"
                       "+0.15*sin(2*PI*110*t)*exp(-3*mod(t+0.25,0.5))"
                       "+0.08*sin(2*PI*220*t)*(0.5+0.5*sin(2*PI*0.25*t))':s=48000:d=30"),
    "assets/se/thunder.wav": "anoisesrc=c=brown:a=0.9:d=1.5,afade=t=out:st=0.1:d=1.4",
    "assets/se/roar.wav": ("aevalsrc='0.6*sin(2*PI*(90+40*sin(2*PI*3*t))*t)*exp(-1.5*t)'"
                           ":s=48000:d=1.5"),
    "assets/se/whoosh.wav": "anoisesrc=c=pink:a=0.6:d=0.8,highpass=f=800,afade=t=in:d=0.3,afade=t=out:st=0.35:d=0.45",
    "assets/se/impact.wav": ("aevalsrc='0.9*sin(2*PI*50*t)*exp(-6*t)+0.4*(random(0)*2-1)*exp(-20*t)'"
                             ":s=48000:d=1.2"),
    "assets/se/kiin.wav": "aevalsrc='0.4*sin(2*PI*3200*t)*exp(-1.2*t)':s=48000:d=2.5",
}


def ff(args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cfg_path = Path(sys.argv[1]).resolve()
    base = cfg_path.parent.parent if cfg_path.parent.name == "configs" else cfg_path.parent
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    font = find_font(cfg.get("font"), base)

    for i, sc in enumerate(cfg["scenes"]):
        p = base / sc["clip"]
        if p.exists():
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        label = p.parent / f".label_{i}.txt"
        label.write_text(f"仮クリップ\n場面{i + 1}\n{sc.get('name', '')}", encoding="utf-8")
        c0, c1 = COLORS[i % len(COLORS)]
        vf = (f"drawtext=fontfile={esc_path(font)}:textfile={esc_path(label)}:expansion=none:"
              f"fontsize=64:fontcolor=white:borderw=5:bordercolor=black:line_spacing=20:"
              f"x=(w-text_w)/2:y=(h-text_h)/2,"
              f"drawtext=fontfile={esc_path(font)}:text='%{{pts\\:hms}}':"
              f"fontsize=48:fontcolor=yellow:borderw=4:bordercolor=black:x=(w-text_w)/2:y=h*0.62")
        ff(["-f", "lavfi", "-i", f"gradients=s=720x1280:r=24:c0={c0}:c1={c1}:speed=0.03:d=5",
            "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", str(p)])
        label.unlink()
        print(f"仮クリップを作成: {p}")

    for rel, src in SOUNDS.items():
        p = base / rel
        if p.exists():
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        ff(["-f", "lavfi", "-i", src, "-ac", "2", "-ar", "48000", str(p)])
        print(f"仮の音を作成: {p}")


if __name__ == "__main__":
    main()
