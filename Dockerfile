# The live site: the built pages, the published figures and the server. The machine learning tools stay out of it.
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY requirements-app.txt ./
RUN pip install --no-cache-dir --no-deps -r requirements-app.txt && pip check
COPY src/ src/
COPY db/ db/
COPY web/public/data/release.json web/public/data/release.json
COPY --from=web /web/dist web/dist
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=8000
USER nobody
EXPOSE 8000
CMD ["python", "-m", "lantern_app"]
