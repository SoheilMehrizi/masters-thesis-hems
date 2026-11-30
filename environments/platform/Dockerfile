FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS web
WORKDIR /web
COPY platform/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY platform/web/index.html platform/web/vite.config.js ./
COPY platform/web/src ./src
COPY platform/web/public ./public
RUN npm run build

FROM python:3.11-slim@sha256:61e01f72680f86a5279ad510818ab7b2ee9f049822589d4e34e33e044360356c AS dependencies
ENV PYTHONPATH=/app/src:/opt/platform PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY environments/platform/requirements.lock /locks/platform.txt
RUN pip install --no-cache-dir --target /opt/platform -r /locks/platform.txt
ENTRYPOINT ["python", "-m", "hems_sim.platform.container"]

FROM dependencies AS base
COPY src/hems_sim src/hems_sim
COPY configs/simulation configs/simulation
COPY environments/platform/001_runs.sql environments/platform/001_runs.sql

FROM base AS api
COPY --from=web /web/dist platform/web/dist
CMD ["api"]

FROM dependencies AS worker
COPY environments/platform/requirements-graph.lock /locks/graph.txt
COPY environments/simulation/requirements.lock /locks/simulation.txt
RUN pip install --no-cache-dir --target /opt/graph -r /locks/graph.txt && \
    sed '/^torch==/d' /locks/simulation.txt > /locks/simulation-cpu.txt && \
    pip install --no-cache-dir --target /opt/simulation -r /locks/simulation-cpu.txt && \
    pip install --no-cache-dir --target /opt/simulation --no-deps \
        --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu'
ENV PYTHONPATH=/app/src:/opt/platform:/opt/graph:/opt/simulation:/app/vendor/CityLearn
COPY src/hems_sim src/hems_sim
COPY configs/simulation configs/simulation
CMD ["worker"]
