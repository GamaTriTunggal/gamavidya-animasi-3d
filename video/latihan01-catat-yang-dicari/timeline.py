# Jadwal video latihan ebook: mulai tiap baris (detik) + penanda adegan untuk Blender/pasca-render.
#   python3 video/latihan01-catat-yang-dicari/timeline.py   → out/latihan01/voice-mix.wav + blender/data/latihan01_timeline.json
# 0–0,9 Dimas melangkah masuk sambil melihat rak (kejadian terlihat di detik pertama) → bertanya → Bu Ratna menjawab sambil
# meraih pulpen → sela dekat: garis ke-4 «baterai jam» → Dimas heran → Bu Ratna menjelaskan → halaman buku + semboyan.
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'voice'))
from episode import build_timeline

START = {1: .55, 2: 2.35, 3: 5.6, 4: 7.8}
END = 15.6
EXTRA = dict(walk_end=.9,       # Dimas sampai di depan meja
             shot_ratna=2.25,   # dari jalan, di balik bahu Dimas: Bu Ratna menjawab
             pen_take=3.45,     # tangan kanan meraih pulpen di halaman kanan
             shot_write=4.2,    # sela dekat: pulpen menulis
             stroke=4.85,       # garis hitungan ke-4 muncul
             pen_down=5.5,      # pulpen kembali diletakkan
             shot_dimas=5.5,    # Dimas heran
             shot_explain=7.7,  # Bu Ratna menjelaskan
             shot_note=11.45)   # halaman buku dari atas + semboyan sampai akhir
build_timeline('latihan01', START, END, (0, 0), [], extra=EXTRA, max_pause=.22)
