#!/usr/bin/env python3
"""Make the upstream netcat response valid HTTP for reverse proxies."""
from pathlib import Path
import re

path = Path("wisecow.sh")
source = path.read_text()
if "Content-Length: %s" in source:
    print("HTTP framing already patched.")
    raise SystemExit(0)

replacement = r'''    local body bytes
    body=$(printf '<pre>%s</pre>' "$(cowsay "$mod")")
    bytes=$(printf '%s' "$body" | wc -c)
    printf 'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: %s\r\nConnection: close\r\n\r\n%s' "$bytes" "$body" > "$RSPFILE"'''
pattern = r"(?ms)^[ \t]*cat <<EOF > \$RSPFILE[ \t]*\n.*?^[ \t]*EOF[ \t]*$"
updated, count = re.subn(pattern, lambda _: replacement, source)
if count != 1:
    raise SystemExit("Upstream source differs; inspect handleRequest before editing.")
path.write_text(updated)
print("Added standards-compliant HTTP response headers; original fortune/cowsay/netcat logic retained.")
