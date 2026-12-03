#!/bin/sh
# Live dashboard of the project inside VS Code: starts the local web server (this computer only) and prints its address.
# Open the address inside VS Code: Ctrl+click it in this terminal, or Ctrl+Shift+P > "Simple Browser: Show" and paste it.
cd "$(dirname "$0")" && UWSN_ROOT="$(cd ../../../.. && pwd)" && . "$UWSN_ROOT/analysis/uwsn_env.sh" || exit 1
PORT="${UASN_PORT:-8765}"
if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); sys.exit(0 if s.connect_ex(('127.0.0.1', int(sys.argv[1])))==0 else 1)" "$PORT"; then
  echo "The dashboard is already running:  http://localhost:$PORT   (Ctrl+click to open it inside VS Code)"
  exit 0
fi
PYTHONDONTWRITEBYTECODE=1 exec python3 -B server.py "$@"
