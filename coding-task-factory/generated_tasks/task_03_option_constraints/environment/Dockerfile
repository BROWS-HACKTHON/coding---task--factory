FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone --branch 8.5.1 --depth 1 https://github.com/pallets/click.git /app \
    && test "$(git rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"

RUN python -m pip install --no-cache-dir flit_core==3.12.0 pytest==9.2.0 \
    && python -m pip install --no-cache-dir --no-build-isolation --no-deps -e .

ENV PYTHONPATH=/app/src
