# Folder contoh: animasi 3D pakai AI

Folder ini pendamping ebook “Animasi 3D Pakai AI” dari Gamavidya. Isinya tokoh, tempat, skrip, dan aturan yang kami pakai
untuk membuat video animasi pendek, ditambah satu video latihan yang bisa langsung kamu render.

Kamu tidak perlu membaca kode di sini. Claude yang membacanya dan mengerjakannya; kamu cukup memberi perintah dengan bahasa
biasa, seperti di ebook.

## Isi

| Folder atau berkas | Isinya |
| --- | --- |
| `CLAUDE.md` | Aturan yang dibaca Claude setiap kali mulai bekerja di folder ini |
| `render.py` | Satu perintah untuk membuat video dari awal sampai jadi |
| `blender/example_cast.py` | Tokoh contoh: Bu Ratna dan Mas Bayu (penjaga warung), Dimas dan Lia (pembeli) |
| `blender/warung.py` | Tempat contoh: warung kelontong dengan rak, meja, dan buku catatan |
| `blender/scenes/` | Adegan tiap video (gerak dan kamera) serta penyusun videonya |
| `blender/reach.py` | Menghitung sudut lengan supaya tangan tepat di benda yang dipegang |
| `blender/checks.py` | Cek fisika: mencari bagian tubuh yang menembus benda sebelum render |
| `voice/` | Skrip suara (Google Gemini) beserta pemeriksaan transkripnya |
| `video/latihan01-catat-yang-dicari/` | Naskah dan jadwal video latihan |
| `out/latihan01/voice/` | Rekaman suara video latihan, sudah jadi |
| `assets/`, `engine/` | Efek suara dan huruf yang dipakai di video |

## Alat yang dibutuhkan

- **Blender 5.2** atau lebih baru (gratis, blender.org)
- **Python 3.9** atau lebih baru, dengan **Pillow**
- **FFmpeg**

Periksa dengan:

```
python render.py --cek
```

Di Mac, ganti `python` dengan `python3` pada semua perintah di halaman ini.

## Membuat video latihan

```
python render.py latihan01
```

Hasilnya `out/latihan01-catat-yang-dicari.mp4`, video 16 detik. Di komputer kami lamanya sekitar 10 menit (PC Windows
dengan kartu grafis AMD RX 7600) sampai 16 menit (MacBook Air M5).

Gambar diam di detik tertentu, tanpa render penuh:

```
python render.py latihan01 --gambar 1,3,6,9,13
```

Gambarnya ada di `blender/out/latihan01/`.

## Mengubah tulisan, gelembung, dan efek suara

Judul, gelembung ucapan, kalimat penutup, dan efek suara ditempel di tahap terakhir (`blender/scenes/post_latihan01.py`).
Sesudah render penuh, tahap itu bisa diulang sendiri tanpa merender adegan lagi:

```
python render.py latihan01 --susun
```

Untuk video latihan, lamanya 16 detik di PC kami. Gambar diam lengkap dengan tulisan, dari hasil render penuh:

```
python render.py latihan01 --susun --gambar 1,3,6,12
```

Gambarnya ada di `blender/out/` (nama `latihan01-test-<detik>.png`). Kalau suara atau adegan berubah, render penuh lagi.

Tahap susun video juga membuat sampul, `out/latihan01-sampul.jpg`: bingkai detik 3 dengan judul besar di tengah-bawah,
supaya tetap terlihat saat halaman profil Instagram memotong sampul menjadi 3:4.

## Efek suara

`assets/sfx-kenney/` berisi 479 efek suara dari Kenney (kenney.nl), lisensi CC0: langkah kaki, buku, koin, klik, benturan,
dan nada pendek. Video latihan memakai lima di antaranya.

## Suara

Suara video latihan sudah tersedia, jadi video latihan tidak membutuhkan kunci apa pun. Untuk membuat suara baru, kamu
butuh kunci Google Gemini milikmu sendiri, disimpan di `.local/gemini-key.txt`. Folder `.local` tidak pernah ikut
tersimpan ke Git. Caranya ada di ebook bab 9.

## Ketentuan pakai

Lihat `LICENSE` dan `LISENSI-ASET.md`. Intinya: isi folder ini boleh kamu pakai dan ubah untuk videomu sendiri, termasuk
video jualan.
