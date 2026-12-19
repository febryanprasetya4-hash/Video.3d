# Pustaka Backsound

10 musik latar instrumental (tanpa vokal) buat editing video, dibuat dengan ElevenLabs Music dari akun pemilik repo ini.

- **Daftar + durasi + tempo:** [`KATALOG.md`](KATALOG.md), versi mesin: `catalog.json`
- **Sumber prompt:** `music_list.tsv`
- **Generate ulang / tambah lagu:** tambahkan baris di `music_list.tsv`, lalu `python3 generate_music.py` (lagu yang sudah ada dilewati, jadi tidak memakai kredit lagi)

| File | Mood | Durasi | Cocok buat |
|---|---|---|---|
| `lofi-santai.mp3` | Lo-fi, kalem | 90 s | Vlog harian, study with me, aesthetic |
| `pop-ceria.mp3` | Pop upbeat, happy | 60 s | Vlog liburan, review produk |
| `cinematic-epik.mp3` | Orkestra, naik ke klimaks | 90 s | Intro, trailer, opening |
| `inspiratif-korporat.mp3` | Optimis, profesional | 90 s | Tutorial, presentasi, promosi |
| `tropical-summer.mp3` | Tropical house, cerah | 75 s | Travel, pantai, lifestyle |
| `hiphop-energik.mp3` | Trap, hype | 60 s | Olahraga, gaming, before-after |
| `akustik-hangat.mp3` | Folk akustik, tulus | 90 s | Cerita personal, keluarga, masak |
| `piano-haru.mp3` | Piano sedih, menyentuh | 90 s | Momen haru, tribute |
| `misteri-tegang.mp3` | Suspense, gelap | 60 s | Horor, investigasi, storytime |
| `funky-lucu.mp3` | Funk jenaka | 60 s | Konten lucu, sketch, fail |

## Tips pemakaian
- Semua sudah dinormalisasi ke sekitar -16 LUFS. Di bawah suara orang ngomong, turunkan 12–18 dB, atau pakai ducking otomatis (`media-use/scripts/audio-duck.mjs`).
- Butuh lebih panjang dari durasinya? Loop bagian tengah dan crossfade 1–2 detik, atau generate ulang dengan durasi lebih panjang.
- Potongan video sinkron beat: `scene-and-beat` (`scenebeat.py beats` / `montage`).

## Lisensi
Dibuat lewat akun ElevenLabs berbayar (paket Creator). Pemakaian komersial ikut syarat layanan ElevenLabs untuk paket berbayar.
