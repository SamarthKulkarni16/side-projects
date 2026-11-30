#!/bin/bash
# Starts the PDF Splitter server (if not running) and opens it in the browser.
cd "$(dirname "$0")"
if ! ss -ltn | grep -q '127.0.0.1:8790 '; then
  setsid nohup /home/ubuntu/venvs/pdfsplit/bin/python app.py >> server.log 2>&1 < /dev/null &
  for i in $(seq 1 20); do ss -ltn | grep -q '127.0.0.1:8790 ' && break; sleep 0.5; done
fi
[ "$1" = "--no-open" ] || (xdg-open http://127.0.0.1:8790 >/dev/null 2>&1 &)
