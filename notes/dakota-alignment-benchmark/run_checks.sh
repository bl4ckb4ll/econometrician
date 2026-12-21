#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
