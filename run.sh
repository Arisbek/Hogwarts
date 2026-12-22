#!/bin/sh
cd "$(dirname "$0")"
echo "Laptop: http://localhost:8000"
for ip in $(hostname -I); do case "$ip" in *:*|172.1[7-9].*) ;; *) echo "Phone:  http://$ip:8000" ;; esac; done
exec .venv/bin/python -m uvicorn web.app:app --host 0.0.0.0 --port 8000 --log-level warning
