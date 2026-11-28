#!/usr/bin/env bash
# Restart the dashboard, and check the session list and chat origins.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
P="$DUO_DASHBOARD_PORT"
"$DUO_HOME/duo.sh" dashboard >/dev/null
sleep 1
curl -s -m 20 "localhost:$P/api/sessions" | python3 -c '
import json, sys
for s in json.load(sys.stdin)["sessions"]:
    print("session", s["session"], s["state"], "live" if s["live"] else "")'
for k in 1 2; do
  curl -s -m 30 "localhost:$P/api/session/$k/chat" | python3 -c '
import json, sys, datetime
d = json.load(sys.stdin)
o = d.get("origin")
print(len(d["messages"]), "chat messages; recording started", datetime.datetime.utcfromtimestamp(o).strftime("%H:%M:%S") if o else None)'
done
echo "page has follow mode: $(curl -s -m 20 "localhost:$P/" | grep -c followTarget)"
