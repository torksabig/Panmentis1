FROM node:22-alpine AS ossi-frontend
WORKDIR /build/ossi
COPY ossi/package.json ossi/package-lock.json ./
RUN npm ci
COPY ossi/ ./
RUN npm run type-check && npm run build

FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=5000
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=ossi-frontend /build/ossi/dist /app/ossi/dist
EXPOSE 5000
CMD ["gunicorn", "--preload", "--bind", "0.0.0.0:5000", "--workers", "2", "--access-logfile", "-", "app:app"]
