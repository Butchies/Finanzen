# Debian 11: neuere Images starten auf der EX2 Ultra nicht (große Speicherseiten)
FROM arm32v7/debian:bullseye-slim
# Debian 11 ist seit 31.08.2026 ohne Support, die Sicherheitsquelle liefert 404: nur die Hauptquelle nutzen
RUN { echo "deb http://deb.debian.org/debian bullseye main" > /etc/apt/sources.list \
   && apt-get update && apt-get install -y --no-install-recommends python3 python3-pip python3-cffi-backend tesseract-ocr tesseract-ocr-deu; } \
 || { echo "deb http://archive.debian.org/debian bullseye main" > /etc/apt/sources.list \
   && apt-get update && apt-get install -y --no-install-recommends python3 python3-pip python3-cffi-backend tesseract-ocr tesseract-ocr-deu; }
RUN rm -rf /var/lib/apt/lists/*
COPY wheels /wheels
RUN pip3 install --no-cache-dir --no-deps --no-index /wheels/*.whl && rm -rf /wheels \
 && useradd --uid 10001 --create-home finanz && mkdir /data && chown finanz:finanz /data
WORKDIR /app
COPY web ./
ENV FINANZ_DATA=/data PYTHONDONTWRITEBYTECODE=1
USER finanz
CMD ["python3", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
