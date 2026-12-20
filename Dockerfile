FROM node:22-bookworm-slim AS web
WORKDIR /src
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY pages pages
COPY public public
COPY *.js *.mjs *.tsx tsconfig.json ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN ./node_modules/.bin/next build --webpack

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl libgomp1 && rm -rf /var/lib/apt/lists/* && useradd -m rescue
COPY requirements.txt .
RUN grep -vE '^(playwright|psutil|pyee)==' requirements.txt > runtime.txt && pip install --no-cache-dir -r runtime.txt
COPY *.py alembic.ini ./
COPY migrations migrations
RUN python vision.py && mkdir private && chown rescue private
COPY --from=web /src/out out
USER rescue
EXPOSE 8360
CMD ["sh","-c","python -m alembic upgrade head && python seed.py && exec python -m uvicorn main:app --host 0.0.0.0 --port 8360"]
