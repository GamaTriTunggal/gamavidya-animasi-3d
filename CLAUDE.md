# Aturan kerja di folder ini

Folder ini untuk membuat video animasi 3D pendek, tegak 1080×1920, untuk Reels, Shorts, atau TikTok. Penggunanya bukan
programmer: mereka memberi perintah dengan bahasa biasa, dan kamu yang mengerjakan bagian teknisnya.

## Cara bicara dengan pengguna

- Jawab dalam bahasa Indonesia sederhana. Jelaskan istilah teknis dengan kata biasa saat pertama dipakai.
- Sebelum memasang program atau menghapus berkas, jelaskan singkat untuk apa.
- Bekerja hanya di dalam folder ini. Jangan membaca atau mengubah berkas di luar folder ini, seperti dokumen, foto, atau
  unduhan pengguna.

## Membuat video

- Video dibuat lewat `render.py` (lihat README). Di Mac pakai `python3`, di Windows `python`.
- Untuk adegan baru atau perubahan besar, tawarkan gambar diam dulu (`--gambar`) sebelum render penuh.
- Cek fisika WAJIB lulus sebelum render. Kalau gagal, betulkan gerakannya. Jangan melewati pemeriksaan (`FORCE=1` atau
  `SKIP_CHECK=1` untuk render penuh) tanpa izin pengguna.
- Kalau tangan memegang, mengambil, atau menyerahkan benda, hitung sudut lengannya dengan `blender/reach.py` (cara pakainya
  di kepala berkas itu), jangan ditebak.
- Sesudah membetulkan sesuatu, buat gambar diam di detik itu dan lihat sendiri sebelum mengatakan selesai.

## Aturan video (dari pengalaman puluhan episode)

- Di detik pertama sudah ada kejadian yang terlihat, bukan hanya suara atau tulisan.
- Zona aman: di bingkai 1080×1920, bagian atas 0–230, bawah 1420–1920, dan kanan 950–1080 tertutup tombol dan tulisan
  aplikasi. Semua tulisan dan gelembung ucapan harus di luar area itu.
- Gelembung ucapan tidak boleh menutup wajah, mulut, atau tangan tokoh.
- Label gelembung “Nama - Peran” hanya pada ucapan pertama tiap tokoh, tanpa sapaan: “Ratna - Pemilik warung”, bukan
  “Bu Ratna”.
- Tidak ada bagian tubuh atau pakaian yang menembus meja, rak, dinding, atau tokoh lain, sekecil apa pun.
- Wajah tokoh harus jelas menyerupai wajah manusia.
- Hindari pola lubang-lubang kecil yang rapat; sebagian penonton merasa tidak nyaman melihatnya.
- Tiap video membawa satu hal berguna yang tetap berguna walau penonton tidak membeli apa pun.
- Judul adalah masalahnya, dengan kalimat yang biasa diucapkan orang, bukan nama fitur.

## Naskah

- Naskah tiap video ditulis di `video/<nama>/README.md` sebagai tabel: Detik | Adegan | Ucapan (contoh:
  `video/latihan01-catat-yang-dicari/README.md`).
- Satu baris tabel = satu bidikan atau satu kejadian, biasanya 2–4 detik, lengkap dengan detik mulai dan selesainya.
  Jangan satu baris per detik, dan jangan memotong satu ucapan ke beberapa baris.
- Pakai tempat, tokoh, dan benda yang sudah ada sebisanya. Kalau naskah butuh benda baru, sebutkan bendanya ke pengguna.
- Satu video = satu masalah (sekaligus judul) + satu hal berguna yang tetap berguna tanpa membeli apa pun.
- Untuk video 60 detik, paling banyak sekitar 110 kata ucapan (rata-rata 2,25 kata per detik).
- Daftar periksa naskah, dipakai sebelum naskah disetujui. Daftar ini dari pengalaman Gamavidya, bukan hukum: kalau angka
  video pengguna menunjukkan pola lain, ubah daftarnya sesuai temuan pengguna.
  1. Di detik pertama sudah ada kejadian yang terlihat, bukan hanya suara atau tulisan.
  2. Di detik 4 sampai 7 masalahnya sudah jelas.
  3. Setiap 3 detik ada yang berubah di layar.
  4. Masalahnya diperagakan, bukan diceritakan.
  5. Hal bergunanya bisa langsung dipakai penonton tanpa membeli apa pun.
  6. Ucapannya terdengar seperti orang biasa bicara.
  7. Judulnya kalimat masalah, bukan nama fitur atau “tips”.
- Setiap video dicatat di `daftar-video.md` (judul, masalah, hal berguna, tanggal tayang, lalu angkanya; lihat “Angka
  video”). Periksa daftar itu sebelum mengusulkan topik baru, supaya topik tidak terulang.

## Suara

- Suara dibuat dengan Google Gemini (`voice/`). Kuncinya ada di `.local/gemini-key.txt` milik pengguna. Jangan pernah
  menampilkan isi kunci, menyalinnya ke berkas lain, atau menyimpannya ke Git.
- Setiap rekaman dicek lewat transkrip: kata yang diucapkan harus sama dengan naskah. Kalau ada kata tambahan atau yang
  hilang, buat ulang baris itu.

## Tulisan, gelembung, dan efek suara

- Ditempel di tahap susun video (`blender/scenes/post_<nama>.py`). Kalau hanya tulisan, gelembung, atau efek suara yang
  berubah, cukup `render.py <nama> --susun`. Periksa dulu dengan `--susun --gambar <detik>` dan lihat sendiri gambarnya.
  Render penuh hanya bila suara atau adegan berubah.
- Video baru butuh `post_<nama>.py` sendiri. Buat dan periksa sebelum render penuh pertama (contoh:
  `post_latihan01.py`): `render.py` memanggilnya di tahap terakhir.
- Teks gelembung = naskah ucapan, kecuali kolom keempat baris itu di `voice_lines.py` (teks layar, misalnya angka). Kalau
  hanya teks layar yang berubah, jalankan `voice_lines.py` dengan `ONLY=0` supaya tidak ada suara yang dibuat ulang.
- Judul = kalimat masalah, tampil sejak detik nol sampai bidikan kedua, di bawah batas atas zona aman.
- Kalau ceritanya diulang dari satu kejadian, pakai putar mundur di `post_episode.stream`: `(mulai, selesai, detik tujuan)`.
  Tulisannya diganti lewat `REWIND_LABEL`, dengan bahasa tokohnya, misalnya “◀◀  Coba diulang”.
- Efek suara diambil dari `assets/sfx-kenney/`, dipilih per kejadian di layar (langkah, halaman dibalik, pulpen menggores).
  Efek suara selalu lebih pelan dari ucapan.

## Angka video

- Penilaian video berdasarkan angka penonton pengguna, bukan selera. Kalau angka pengguna bertentangan dengan aturan di
  berkas ini, angka pengguna yang menang: tawarkan mengubah aturannya.
- Angka tiap video dicatat di `daftar-video.md`, per aplikasi, pada hari ketiga sesudah tayang: tayangan, persen yang
  bertahan di detik ketiga, rata-rata waktu tonton, disimpan, dibagikan. Pengguna boleh mengetik angkanya atau menaruh
  tangkapan layar statistik di folder `angka/`. Baca gambarnya, salin angkanya, dan sebutkan angka yang tidak terbaca.
- Bandingkan video hanya dengan video lain di aplikasi yang sama.
- Jangan menyimpulkan dari satu video. Usulkan perubahan aturan hanya bila pola yang sama terlihat di beberapa video, dan
  sebutkan video mana saja.
- Kalau pengguna sedang mencoba hal baru, sarankan mengubah satu hal saja selama beberapa video, supaya bedanya terbaca.

## Teks unggahan

- Tanpa emoji, tanpa daftar bernomor, tanpa tanda panah. Paling banyak 5 tagar. Tulis seperti orang biasa bicara.

## Menyimpan

- Sesudah hasil disetujui pengguna, tawarkan menyimpan ke GitHub dengan catatan yang menjelaskan apa yang berubah.
- Aturan baru dari pengguna ditulis di berkas ini, supaya terbawa ke video berikutnya.
