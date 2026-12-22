# Video latihan: Catat yang dicari

Video 16 detik dengan Bu Ratna dan Dimas, untuk bab 5 ebook. Dibuat dengan:

```
python render.py latihan01
```

## Satu hal berguna di video ini

Catat barang yang dicari pembeli tapi sedang habis. Yang paling sering ditanyakan adalah daftar belanja stok besok.

## Naskah

| Detik | Adegan | Ucapan |
| --- | --- | --- |
| 0–2,25 | Dimas melangkah masuk sambil melihat rak. Judul «Barang dicari, tapi habis». | **Dimas - Pembeli:** "Bu, ada baterai jam?" |
| 2,25–4,2 | Dari jalan, di balik bahu Dimas: Bu Ratna di meja dengan buku catatan dan pulpen. | **Ratna - Pemilik warung:** "Habis, Mas. Bentar, saya catat dulu." |
| 4,2–5,5 | Dekat: pulpen menggores, «Baterai jam» dari 3 jadi 4 garis hitungan. | |
| 5,5–7,7 | Wajah Dimas dari balik meja, heran. | **Dimas:** "Lho, yang nggak ada kok malah dicatat?" |
| 7,7–11,45 | Bu Ratna dari sisi Dimas, mengangguk kecil. | **Ratna:** "Yang sering dicari tapi nggak ada, itu yang besok saya beli buat stok." |
| 11,45–15,6 | Halaman buku dari atas, ditutup kalimat «Catat yang dicari, bukan cuma yang terjual.» | |

## Berkas

- `voice_lines.py`: naskah ucapan dan suasana tiap baris. Membuat ulang suara butuh kunci Google Gemini (ebook bab 9).
- `timeline.py`: jadwal detik tiap ucapan dan tiap pergantian adegan.
- `textures.py`: gambar dua halaman buku catatan (`blender/tex/latihan01_*.png`).
- Adegan: `blender/scenes/latihan01.py`. Susun video: `blender/scenes/post_latihan01.py`.

Suara: Bu Ratna = Gacrux, Dimas = Umbriel (`voice/voices.py`).
