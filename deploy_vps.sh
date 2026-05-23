#!/bin/bash

echo "--- Memulai Setup VPS untuk Kallive Lite ---"

# 1. Pastikan folder output ada
mkdir -p ~/kallive/output_vod

# 2. Setup Nginx
echo "[1/4] Mengatur Konfigurasi Nginx..."
sudo cp ~/kallive/kallive_nginx.conf /etc/nginx/sites-available/kallive
sudo ln -sf /etc/nginx/sites-available/kallive /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# 3. Restart Nginx
echo "[2/4] Merestart Nginx..."
sudo nginx -t && sudo systemctl restart nginx

# 4. Matikan Flask lama jika ada
echo "[3/4] Membersihkan proses Flask lama..."
pkill -f "python3 app.py" || true

# 5. Jalankan Flask baru di background
echo "[4/4] Menjalankan Flask di background..."
cd ~/kallive
nohup python3 app.py > flask.log 2>&1 &

echo "--- Setup Selesai! Silakan cek kallive.site ---"
