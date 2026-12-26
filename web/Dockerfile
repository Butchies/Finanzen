FROM python:3.12-slim-trixie AS wheels
ARG TARGETARCH
WORKDIR /build
COPY requirements.txt .
# On 32-bit ARM some packages publish source distributions only.
RUN if [ "$TARGETARCH" = arm ] || [ "$(dpkg --print-architecture)" = armhf ]; then \
      apt-get update && apt-get install -y --no-install-recommends build-essential cargo rustc pkg-config libssl-dev libffi-dev libxml2-dev libxslt1-dev zlib1g-dev; \
    fi && pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-deu && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=wheels /wheels /wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt && rm -rf /wheels && useradd --uid 10001 --create-home finanz && mkdir /data && chown finanz:finanz /data
COPY *.py schema.json ./
COPY static ./static
ENV FINANZ_DATA=/data PYTHONDONTWRITEBYTECODE=1
USER finanz
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
