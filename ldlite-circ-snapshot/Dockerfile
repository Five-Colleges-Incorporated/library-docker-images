# syntax=docker/dockerfile:1

ARG PYTHON_VERSION=3.15
ARG PYTHON=registry.hub.docker.com/library/python:${PYTHON_VERSION}-slim
FROM ${PYTHON} AS python

FROM python AS builder
RUN apt-get update
RUN apt-get install -y --no-install-recommends build-essential libpq-dev

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
WORKDIR /app
ARG REQUIREMENTS_FILE=requirements.lock
ADD ${REQUIREMENTS_FILE} requirements.txt

RUN <<UV
#! /usr/bin/env bash
set -euo pipefail
uv venv --no-managed-python
uv pip install --no-cache -r requirements.txt
UV

FROM python AS ldlite_circ_snapshot
RUN <<APT
#! /usr/bin/env bash
set -euo pipefail
apt-get update
apt-get install -y --no-install-recommends libpq5
rm -rf /var/lib/apt/lists/*
APT
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY ./do_main.py /app/

CMD [".venv/bin/python", "./do_main.py"]
