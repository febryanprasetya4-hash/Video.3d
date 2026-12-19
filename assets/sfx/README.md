# Pustaka Sound Effect

100 sound effect buat editing video, dibuat dengan ElevenLabs (model `eleven_text_to_sound_v3`) dari akun pemilik repo ini.

- **Daftar lengkap + durasi:** [`KATALOG.md`](KATALOG.md), versi mesin: `catalog.json`
- **Sumber prompt:** `sfx_list.tsv` (kategori, nama file, durasi, prompt bahasa Inggris)
- **Generate ulang / tambah SFX:** tambahkan baris di `sfx_list.tsv`, lalu `python3 generate_sfx.py` (file yang sudah ada dilewati)

## Kategori

| Folder | Isi | Jumlah |
|---|---|---|
| `transisi/` | whoosh, swoosh, swipe, zoom, glitch, tape stop, reverse cymbal | 15 |
| `ui/` | pop, klik, notifikasi, sukses/error, ketik, shutter, kasir, getar HP | 15 |
| `impact/` | cinematic hit, bass drop, pukulan, thud, clang, boom, braam | 10 |
| `ketegangan/` | riser, drone, detak jantung, jam, sting, snare roll | 8 |
| `komedi/` | boing, suling, record scratch, jangkrik, rimshot, trombone sedih, ketawa, tepuk tangan | 12 |
| `teks/` | mesin tik, pop teks, ding, sparkle, shimmer, glitch, beep | 8 |
| `alam/` | hujan, petir, angin, burung, ombak, jangkrik malam, api unggun, kota, kafe, hutan (±10 detik, buat ambience) | 10 |
| `manusia/` | sorakan, terkesiap, "wow", langkah kaki, ketuk/derit pintu, napas, tepuk kecil | 8 |
| `objek/` | koin, uang, kertas, halaman, resleting, gelas, flash, nada dering | 8 |
| `scifi/` | laser, power up/down, robot, teleport, hologram | 6 |

## Tips pemakaian
- **Transisi:** taruh whoosh ±0.1–0.2 detik *sebelum* potongan, supaya puncaknya pas di cut.
- **Teks/caption:** `teks/teks-pop` atau `ui/pop-kecil` pas kata muncul; jangan di setiap kata, cukup di poin penting.
- **Ambience (`alam/`):** pasang pelan (-20 sampai -25 dB di bawah suara) dan di-loop kalau videonya lebih panjang.
- **Volume:** semua file sudah dinormalisasi ke puncak sekitar -1 dB, jadi pasti perlu diturunkan di mixing. Patokan: SFX -12 sampai -18 dB di bawah suara, ambience -20 sampai -25 dB.

## Lisensi
Dibuat lewat akun ElevenLabs berbayar (paket Creator). Pemakaian komersial ikut syarat layanan ElevenLabs untuk paket berbayar.
