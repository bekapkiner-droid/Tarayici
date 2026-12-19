#!/usr/bin/env python3
"""Video linkinden (YouTube, Instagram, TikTok...) Claude'a atilacak okunabilir paket cikarir.

Kullanim:
    python oku.py LINK [LINK ...]
    python oku.py LINK --kare              # kareleri de cikar (video indirir, yavas)
    python oku.py LINK --tarayici chrome   # Instagram/giris isteyen videolar icin cerez
    python oku.py --dosya video.mp4        # bilgisayardaki bir dosyayi oku

Cikti: cikti/<video>/ozet.txt  (+ kareler/ varsa). ozet.txt'yi sohbete yapistir/at.
"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path

CIKTI = Path("cikti")


def calistir(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def yt_dlp(*args):
    return calistir([sys.executable, "-m", "yt_dlp", *args])


def vtt_temizle(metin):
    """VTT altyazisindan zaman damgalarini ve tekrar eden satirlari ayikla."""
    satirlar, gorulen = [], set()
    for s in metin.splitlines():
        s = s.strip()
        if not s or s.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or "-->" in s:
            continue
        s = re.sub(r"<[^>]+>", "", s).strip()
        if s and s not in gorulen:
            gorulen.add(s)
            satirlar.append(s)
    return "\n".join(satirlar)


def whisper_cevir(ses_yolu, model):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return "(faster-whisper kurulu degil: pip install faster-whisper)"
    m = WhisperModel(model, compute_type="int8")
    segs, bilgi = m.transcribe(str(ses_yolu), vad_filter=True)
    out = [f"(dil: {bilgi.language})"]
    for s in segs:
        out.append(f"[{int(s.start)//60:02d}:{int(s.start)%60:02d}] {s.text.strip()}")
    return "\n".join(out)


def kareler_cikar(video, klasor, aralik):
    if not shutil.which("ffmpeg"):
        return "ffmpeg kurulu degil, kareler cikarilamadi."
    klasor.mkdir(exist_ok=True)
    r = calistir(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-vf",
                  f"fps=1/{aralik},scale=640:-1", "-frames:v", "40",
                  str(klasor / "k_%03d.jpg")])
    return "" if r.returncode == 0 else r.stderr[-300:]


def isle(girdi, args):
    yerel = args.dosya
    CIKTI.mkdir(exist_ok=True)
    cerez = ["--cookies-from-browser", args.tarayici] if args.tarayici else []
    parcalar, hedef = [], None

    if yerel:
        p = Path(girdi)
        hedef = CIKTI / re.sub(r"\W+", "_", p.stem)[:60]
        hedef.mkdir(exist_ok=True)
        parcalar.append(f"DOSYA: {p.name}")
        video = p
    else:
        r = yt_dlp("--no-playlist", "--skip-download", "--dump-single-json", *cerez, girdi)
        if r.returncode != 0:
            print(f"  ! Bilgi alinamadi:\n{r.stderr.strip()[-400:]}")
            return
        d = json.loads(r.stdout)
        ad = re.sub(r"\W+", "_", d.get("title") or d.get("id") or "video")[:60]
        hedef = CIKTI / f"{ad}_{d.get('id','')}"
        hedef.mkdir(exist_ok=True)
        for k in ("title", "uploader", "channel", "upload_date", "duration",
                  "view_count", "like_count", "comment_count", "webpage_url"):
            if d.get(k) is not None:
                parcalar.append(f"{k}: {d[k]}")
        if d.get("description"):
            parcalar.append("\n--- ACIKLAMA ---\n" + d["description"])
        # 1) hazir altyazi (hizli, indirme yok)
        for f in hedef.glob("sub*.vtt"):
            f.unlink()
        yt_dlp("--no-playlist", "--skip-download", "--write-subs", "--write-auto-subs",
               "--sub-langs", "tr.*,en.*", "--sub-format", "vtt", *cerez,
               "-o", str(hedef / "sub"), girdi)
        vtts = sorted(hedef.glob("sub*.vtt"))
        video = None
        if vtts:
            parcalar.append(f"\n--- ALTYAZI ({vtts[0].name}) ---\n" + vtt_temizle(vtts[0].read_text(encoding="utf-8", errors="ignore")))
        # 2) altyazi yoksa sesi indirip yaziya cevir
        ses = None
        if not vtts:
            print("  Altyazi yok, ses indirilip yaziya cevriliyor (biraz surer)...")
            yt_dlp("--no-playlist", "-f", "bestaudio/best", "-x", "--audio-format", "mp3",
                   *cerez, "-o", str(hedef / "ses.%(ext)s"), girdi)
            ses = hedef / "ses.mp3"
            if ses.exists():
                parcalar.append("\n--- KONUSMA (Whisper) ---\n" + whisper_cevir(ses, args.model))
            else:
                parcalar.append("\n(Ses indirilemedi, konusma yaziya cevrilemedi.)")
        if args.kare:
            print("  Video indiriliyor (kareler icin)...")
            yt_dlp("--no-playlist", "-f", "worst[ext=mp4]/worst", *cerez,
                   "-o", str(hedef / "video.mp4"), girdi)
            video = hedef / "video.mp4"

    if yerel:
        ses = hedef / "ses.mp3"
        if shutil.which("ffmpeg"):
            calistir(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-vn", str(ses)])
        if ses.exists():
            parcalar.append("\n--- KONUSMA (Whisper) ---\n" + whisper_cevir(ses, args.model))

    if (args.kare or yerel) and video and Path(video).exists():
        hata = kareler_cikar(video, hedef / "kareler", args.aralik)
        parcalar.append(f"\n--- KARELER ---\n{hedef/'kareler'} klasorunde"
                        + (f" (uyari: {hata})" if hata else ""))
        if not yerel:
            Path(video).unlink(missing_ok=True)
    for gecici in hedef.glob("ses.*"):
        gecici.unlink()
    for f in hedef.glob("sub*.vtt"):
        f.unlink()

    ozet = hedef / "ozet.txt"
    ozet.write_text("\n".join(parcalar), encoding="utf-8")
    print(f"  Tamam -> {ozet}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("girdi", nargs="*", help="video linkleri (ya da --dosya ile dosya yolu)")
    ap.add_argument("--kare", action="store_true", help="kareleri de cikar (video indirir)")
    ap.add_argument("--aralik", type=int, default=4, help="kac saniyede bir kare (varsayilan 4)")
    ap.add_argument("--tarayici", help="cerez icin tarayici: chrome, firefox, edge, safari...")
    ap.add_argument("--model", default="small", help="whisper modeli: tiny/base/small/medium")
    ap.add_argument("--dosya", action="store_true", help="girdi bir yerel dosya")
    args = ap.parse_args()
    girdiler = args.girdi or [input("Video linki: ").strip()]
    for g in girdiler:
        print(f"> {g}")
        isle(g, args)


if __name__ == "__main__":
    main()
