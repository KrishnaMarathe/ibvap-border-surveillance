#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python -m backend.server
