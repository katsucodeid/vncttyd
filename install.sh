#!/data/data/com.termux/files/usr/bin/bash
set -e
pkg update
pkg install -y python git
echo
echo "Dependensi siap. Jalankan: python audit.py"
