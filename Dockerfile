FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    DB_PATH=/data/thaiso.db BACKUP_DIR=/data/backups
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m -u 1000 bot && mkdir -p /data && chown -R bot /app /data
USER bot
# Database + bản sao lưu nằm trong /data: gắn volume vào đây để không mất dữ liệu khi deploy lại.
VOLUME ["/data"]
CMD ["python", "main.py"]
