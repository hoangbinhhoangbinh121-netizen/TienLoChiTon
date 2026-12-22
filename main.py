"""Điểm chạy cho hosting: `python main.py` (panel Pterodactyl, Railway, Render, Docker…). Tương đương `python -m bot.main`."""
import os
import sys

if sys.version_info < (3, 11):
    sys.exit(f"Cần Python 3.11 trở lên (đang là {sys.version.split()[0]}). Đổi phiên bản Python trong cài đặt hosting.")

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from bot.main import main  # noqa: E402

if __name__ == "__main__":
    main()
