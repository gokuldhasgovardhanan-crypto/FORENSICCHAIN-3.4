FROM node:24-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgl1 libglib2.0-0 libgomp1 tesseract-ocr tesseract-ocr-eng fonts-dejavu-core ffmpeg \
 && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 analyst && install -d -o analyst -g analyst /home/analyst/.fc23-runs
COPY requirements.txt ./
RUN pip install --disable-pip-version-check --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY ai_engine ./ai_engine
COPY weights ./weights
COPY scripts ./scripts
COPY --from=web /build/dist ./frontend/dist
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER analyst
CMD ["uvicorn","backend.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
