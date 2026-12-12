# syntax=docker/dockerfile:1
# Policy Pulse AI: two images from one file.
#   --target backend       FastAPI service
#   --target frontend-run  Next.js standalone server

# ---------- Backend ----------
FROM python:3.11-slim AS backend
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY app ./app
COPY scripts ./scripts
COPY eval ./eval
# The lock file pins every version; all dependencies ship as wheels.
RUN pip install -c requirements.lock .
RUN useradd --uid 10001 --no-create-home policy && mkdir /data && chown policy /data
USER policy
EXPOSE 8011
ENV APP_ENV=production \
    DATA_DIR=/data
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8011/health').status==200 else 1)"
CMD ["uvicorn", "policy_ai.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8011"]

# ---------- Frontend (build) ----------
FROM node:20-slim AS frontend
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# Where the web server finds the API. Fixed when the image is built.
ARG API_URL=http://api:8011
ARG MAX_UPLOAD_MB=20
ENV API_URL=$API_URL MAX_UPLOAD_MB=$MAX_UPLOAD_MB
RUN npm run build

# ---------- Frontend (run, standalone) ----------
FROM node:20-slim AS frontend-run
WORKDIR /web
ENV NODE_ENV=production
COPY --from=frontend /web/.next/standalone ./
COPY --from=frontend /web/.next/static ./.next/static
COPY --from=frontend /web/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
