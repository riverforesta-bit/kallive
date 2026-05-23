# Kallive Lite

Versi simpel dari YLive Studio, difokuskan hanya pada:
1. **Live Streaming Software**: Automasi push stream menggunakan FFmpeg.
2. **VOD Automation**: Pembuatan video loop dari audio dan background untuk diunggah sebagai VOD.

## Struktur Folder
- `lite_orchestrator.py`: Mengatur antrian dan manajemen proses stream via `streams.json`.
- `lite_worker.py`: Worker inti yang menjalankan FFmpeg untuk satu stream.
- `lite_vod.py`: Skrip untuk membuat video VOD loop (mendukung overlay green screen).
- `.env.example`: Contoh konfigurasi environment.

## Cara Penggunaan

### 1. VOD Automation (Membuat Video Loop)
Gunakan ini untuk membuat video panjang dari satu lagu/audio dan background video/gambar yang diulang-ulang.

```bash
python lite_vod.py --audio "lagu.mp3" --video "background.mp4" --output "hasil_vod.mp4"
```

Opsi tambahan:
- `--overlay "green_screen.mp4"`: Menambahkan overlay (misal animasi lirik) di atas background.
- `--short_loop`: Hanya merender 5 detik (untuk testing cepat).

### 2. Live Streaming
Ada dua cara:

#### A. Manual (Satu Stream)
```bash
python lite_worker.py --video "video.mp4" --url "rtmp://a.rtmp.youtube.com/live2" --key "xxxx-xxxx-xxxx-xxxx"
```

#### B. Orchestrator (Banyak Stream sekaligus)
1. Edit `streams.json`.
2. Set `"active": true` pada stream yang ingin dijalankan.
3. Jalankan orchestrator:
```bash
python lite_orchestrator.py
```

## Persyaratan
- Python 3.10+
- FFmpeg terinstal di sistem
- Pip install: `pip install -r requirements.txt`
