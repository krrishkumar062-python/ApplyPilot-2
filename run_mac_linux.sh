#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -c 'import numpy, pypdf' 2>/dev/null || .venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python -X utf8 launch.py
