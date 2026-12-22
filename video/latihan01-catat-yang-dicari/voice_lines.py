# Suara video latihan ebook "Catat yang dicari": tiap baris naskah → WAV bersih + durasi (out/latihan01/lines.json).
#   python3 video/latihan01-catat-yang-dicari/voice_lines.py      (ONLY=2 = buat ulang baris tertentu; ONLY=0 = perbarui teks layar saja, tanpa suara baru)
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'voice'))
from episode import synth_lines

LINES = [  # tokoh, naskah ucapan, suasana
    ('dimas', 'Bu, ada baterai jam?', 'santai, bertanya sambil melihat-lihat rak'),
    ('ratna', 'Habis, Mas. Bentar, saya catat dulu.', 'ramah, sedikit menyesal, lalu sigap mengambil pulpen'),
    ('dimas', 'Lho, yang nggak ada kok malah dicatat?', 'heran dan penasaran, setengah tertawa'),
    ('ratna', 'Yang sering dicari tapi nggak ada, itu yang besok saya beli buat stok.',
     'tenang dan sedikit bangga, seperti berbagi trik warung, mulai langsung dari kata pertama naskah tanpa tambahan, mengalir tanpa jeda panjang'),
]
synth_lines('latihan01', LINES)
print('ok')
