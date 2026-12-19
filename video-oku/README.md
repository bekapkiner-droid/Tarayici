# video-oku

Video linkini (YouTube, Instagram, TikTok...) Claude'un okuyabilecegi metne cevirir.
Senin bilgisayarinda, senin internetinle calisir; kredi/ucret yok.

## Kurulum (bir kez)
1. Python 3.9+ kur (https://python.org). Windows'ta kurulumda "Add to PATH" kutusunu isaretle.
2. Terminalde:
   ```
   pip install -U "yt-dlp[default]" faster-whisper
   ```
3. Sadece `--kare` ve ses icin ffmpeg gerekir: Windows `winget install ffmpeg`, Mac `brew install ffmpeg`.

## Kullanim
```
python oku.py "https://www.youtube.com/watch?v=..."
python oku.py "LINK1" "LINK2"
python oku.py "LINK" --kare               # kareleri de cikar (yavas)
python oku.py "LINK" --tarayici chrome    # Instagram giris isterse
python oku.py video.mp4 --dosya           # bilgisayardaki dosya
```
Sonuc `cikti/<video adi>/ozet.txt` olur (baslik, aciklama, altyazi veya konusma metni).
Bu dosyayi (ve varsa `kareler/` klasorunu) Claude'a at.

Altyazisi olan YouTube videolari birkac saniyede biter, video indirilmez.
Altyazi yoksa ses indirilip bilgisayarinda yaziya cevrilir (kisa videolarda dakikalar).
