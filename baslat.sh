#!/usr/bin/env bash
# Sozlesme Risk Tarayici - tek komutla kurulum ve calistirma (Linux / macOS)
# Kullanim: ./baslat.sh        Test icin (uygulamayi acmadan sadece kur):  ./baslat.sh --sadece-kur
# (Mesajlarda Turkce karakter yok: eski terminallerde bozulmasin.)
set -uo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")" || exit 1
# Finder'dan acilan macOS terminalinde Homebrew yolu PATH'te olmayabilir
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"

SADECE_KUR=0
[ "${1:-}" = "--sadece-kur" ] && SADECE_KUR=1
ADIM="Baslangic"
LOG="logs/kurulum.log"
VPY="venv/bin/python"

bekle() { if [ -t 0 ]; then read -r -n1 -s -p "Press any key to exit . . ." || true; echo; fi; }
hata() {
  echo
  echo "======================================================================"
  echo "HATA: \"$ADIM\" adiminda bir sorun olustu."
  echo "Ayrintilar icin log dosyasi: $PWD/$LOG"
  echo "======================================================================"
  bekle
  exit 1
}

# ---------- 1) ZIP / gecici klasor kontrolu ----------
ADIM="ZIP kontrolu"
zip_hata=0
{ [ -f requirements.txt ] && [ -f app.py ]; } || zip_hata=1
case "$PWD" in /tmp/*|/var/tmp/*|"${TMPDIR:-/tmp}"/*) zip_hata=1 ;; esac
if [ "$zip_hata" = 1 ]; then
  echo
  echo "Proje ZIP icinden veya gecici bir klasorden calistiriliyor (requirements.txt / app.py bulunamadi)."
  echo "Once ZIP'i kalici bir klasore cikarin, sonra cikan klasordeki baslat dosyasini calistirin."
  bekle
  exit 1
fi

mkdir -p logs
echo "===== $(date '+%Y-%m-%d %H:%M:%S') - baslat.sh =====" >> "$LOG"

# ---------- 2) Python bulma ----------
ADIM="Python kontrolu"
PYCMD=""
for c in python3.12 python3.11 python3.13 python3.10 python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys" >/dev/null 2>&1; then PYCMD="$c"; break; fi
done
if [ -z "$PYCMD" ]; then
  echo
  echo "HATA: Python bulunamadi. Python 3.12 icin: https://www.python.org/downloads/"
  echo "macOS: brew install python@3.12     Debian/Ubuntu: sudo apt install python3 python3-venv"
  bekle
  exit 1
fi
PYVER=$("$PYCMD" -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])")
echo "Python bulundu: $PYCMD [surum kodu $PYVER]"
echo "Python: $PYCMD surum kodu $PYVER" >> "$LOG"
if [ "$PYVER" -ge 314 ] || [ "$PYVER" -lt 310 ]; then
  if [ "$PYVER" -ge 314 ]; then
    echo "UYARI: Python 3.14 algilandi: bazi paketler kurulamayabilir, Python 3.12 onerilir."
  else
    echo "UYARI: Python surumu desteklenen 3.10 - 3.13 araliginda degil. Python 3.12 onerilir."
  fi
  if [ -t 0 ]; then
    read -r -p "Yine de devam edilsin mi? [e/H] " yanit
    case "$yanit" in e|E|evet|Evet) ;; *) echo "Iptal edildi."; exit 1 ;; esac
  fi
fi

# ---------- 3) Sanal ortam (venv) ----------
if [ -d venv ] && [ ! -x "$VPY" ]; then
  echo "venv klasoru bozuk, silinip yeniden olusturuluyor..."
  rm -rf venv
fi
if [ ! -d venv ]; then
  ADIM="venv olusturma"
  echo "Sanal ortam (venv) olusturuluyor..."
  if ! "$PYCMD" -m venv venv >> "$LOG" 2>&1; then
    echo "Linux'ta eksik olabilir: sudo apt install python3-venv"
    hata
  fi
  [ -x "$VPY" ] || hata
fi

# ---------- 4) Paketler (requirements.txt degistiyse) ----------
ADIM="Paket kurulumu"
if command -v sha256sum >/dev/null 2>&1; then
  YENI_HASH=$(sha256sum requirements.txt | cut -d' ' -f1)
else
  YENI_HASH=$(shasum -a 256 requirements.txt | cut -d' ' -f1)
fi
ESKI_HASH=""
[ -f venv/.req_hash ] && ESKI_HASH=$(cat venv/.req_hash)
if [ "$YENI_HASH" = "$ESKI_HASH" ]; then
  echo "Paketler guncel, kurulum atlandi."
else
  echo "Paketler kuruluyor. Ilk kurulum birkac dakika surebilir, lutfen bekleyin..."
  "$VPY" -m pip install --disable-pip-version-check -r requirements.txt 2>&1 | tee -a "$LOG"
  [ "${PIPESTATUS[0]}" -eq 0 ] || hata
  echo "$YENI_HASH" > venv/.req_hash
fi

# ---------- 5) .env ----------
ADIM=".env dosyasi"
if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env && echo ".env dosyasi .env.example'dan olusturuldu."
fi

# ---------- 6) Ornek sozlesmeler (etiketlere dokunmaz: --write-labels YOK) ----------
ADIM="Ornek sozlesme uretimi"
if ! ls data/contracts/*.docx data/contracts/*.pdf >/dev/null 2>&1; then
  echo "Ornek sozlesmeler uretiliyor..."
  "$VPY" scripts/generate_sample_contracts.py >> "$LOG" 2>&1 || hata
fi

# ---------- 7) Istege bagli bilesenler (yoksa uyar, durma) ----------
ADIM="Istege bagli bilesen kontrolu"
ollama_var=0
if command -v curl >/dev/null 2>&1; then
  curl -s --noproxy '*' -m 3 http://localhost:11434/api/tags >/dev/null 2>&1 && ollama_var=1
else
  "$VPY" -c "import urllib.request as u;u.build_opener(u.ProxyHandler({})).open('http://localhost:11434/api/tags',timeout=3)" >/dev/null 2>&1 && ollama_var=1
fi
if [ "$ollama_var" = 1 ]; then echo "Ollama bulundu."; else echo "UYARI: Ollama bulunamadi: uygulama hazir aciklama metinleriyle calisacak."; fi
if command -v tesseract >/dev/null 2>&1; then echo "Tesseract bulundu."; else echo "UYARI: Tesseract bulunamadi: taranmis PDF ve fotograflar okunamayacak."; fi

# ---------- 8) Uygulamayi baslat ----------
if [ "$SADECE_KUR" = 1 ]; then echo "Kurulum tamam (--sadece-kur)."; exit 0; fi
ADIM="Uygulamayi baslatma"
echo
echo "Uygulama baslatiliyor. Tarayici kendiliginden acilacak. Kapatmak icin Ctrl+C."
"$VPY" -m streamlit run app.py --server.showEmailPrompt false
rc=$?
# 130 = Ctrl+C ile normal kapanis
if [ "$rc" -ne 0 ] && [ "$rc" -ne 130 ]; then hata; fi
exit 0
