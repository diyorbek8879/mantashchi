"""Montajchi: 'kirish' papkasidagi videolardan jim joylarni kesib, 'tayyor' papkasiga saqlaydi."""
import re
import subprocess
import tempfile
from pathlib import Path

PAPKA = Path(__file__).resolve().parent
KIRISH = PAPKA / "kirish"
TAYYOR = PAPKA / "tayyor"

SHOVQIN = "-35dB"   # bundan past ovoz "jimlik" hisoblanadi
JIMLIK = 0.7        # shuncha soniyadan uzun jimlik kesiladi
ZAXIRA = 0.15       # so'z boshi/oxiri kesilib ketmasligi uchun


def ishga_tushir(buyruq):
    natija = subprocess.run(buyruq, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if natija.returncode != 0:
        raise RuntimeError(natija.stderr[-800:])
    return natija


def gapli_qismlar(video):
    jurnal = ishga_tushir(["ffmpeg", "-hide_banner", "-i", str(video), "-vn",
                           "-af", f"silencedetect=noise={SHOVQIN}:d={JIMLIK}",
                           "-f", "null", "-"]).stderr
    uzunlik = float(ishga_tushir(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(video)]).stdout)
    boshlar = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", jurnal)]
    oxirlar = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", jurnal)]
    if len(oxirlar) < len(boshlar):
        oxirlar.append(uzunlik)

    qismlar, joriy = [], 0.0
    for b, o in zip(boshlar, oxirlar):
        if b + ZAXIRA - joriy > 0.3:
            qismlar.append((joriy, b + ZAXIRA))
        joriy = max(o - ZAXIRA, 0)
    if uzunlik - joriy > 0.3:
        qismlar.append((joriy, uzunlik))
    return qismlar


def montaj(video):
    qismlar = gapli_qismlar(video)
    if not qismlar:
        print("  Ovozli qism topilmadi, o'tkazib yuborildi.")
        return
    with tempfile.TemporaryDirectory() as vaqtincha:
        vaqtincha = Path(vaqtincha)
        for i, (b, o) in enumerate(qismlar):
            ishga_tushir(["ffmpeg", "-y", "-ss", f"{b:.3f}", "-i", str(video),
                          "-t", f"{o - b:.3f}", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
                          "-ar", "48000", str(vaqtincha / f"{i:05}.mp4")])
        royxat = vaqtincha / "royxat.txt"
        royxat.write_text("".join(f"file '{i:05}.mp4'\n" for i in range(len(qismlar))))
        ishga_tushir(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(royxat),
                      "-c", "copy", str(TAYYOR / f"{video.stem}_montaj.mp4")])
    print(f"  Tayyor ({len(qismlar)} ta bo'lak).")


def main():
    KIRISH.mkdir(exist_ok=True)
    TAYYOR.mkdir(exist_ok=True)
    videolar = sorted(v for v in KIRISH.iterdir()
                      if v.suffix.lower() in {".mp4", ".mov", ".mkv", ".avi"})
    if not videolar:
        print(f"Videolarni shu papkaga soling: {KIRISH}")
    for video in videolar:
        print(video.name)
        try:
            montaj(video)
        except Exception as xato:
            print("  Xato:", xato)


if __name__ == "__main__":
    main()
