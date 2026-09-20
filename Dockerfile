# syntax=docker/dockerfile:1
FROM node:22-alpine AS web-build
WORKDIR /build
COPY frontend-react/package*.json ./
RUN npm ci
COPY frontend-react/ ./
ARG VITE_PLATFORM_VIDEO_URL=
ENV VITE_PLATFORM_VIDEO_URL=$VITE_PLATFORM_VIDEO_URL
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SIH_FRONTEND_DIR=/app/frontend-react/dist
COPY backend/requirements.txt backend/requirements-base.txt ./backend/
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY . .
COPY --from=web-build /build/dist ./frontend-react/dist
RUN mkdir -p /var/data/evidence /var/data/clips
EXPOSE 8000
CMD ["sh", "-c", "uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
