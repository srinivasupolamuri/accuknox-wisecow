#!/usr/bin/env python3
"""HTTP/HTTPS application health monitoring with verified TLS."""
import argparse
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("--timeout", type=float, default=5)
    p.add_argument("--ca-file", help="Trust a specific CA or self-signed test certificate")
    p.add_argument("--interval", type=float, default=0,
                   help="Seconds between checks; zero runs once")
    a = p.parse_args()
    if not a.url.startswith(("https://", "http://")) or a.timeout <= 0 or a.interval < 0:
        p.error("provide HTTP(S) URL and valid positive timeout / nonnegative interval")
    context = ssl.create_default_context(cafile=a.ca_file)
    try:
        while True:
            started = time.monotonic()
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                with urllib.request.urlopen(a.url, timeout=a.timeout, context=context) as response:
                    code = response.status
                    up = 200 <= code < 300
                    detail = f"HTTP {code}"
            except urllib.error.HTTPError as exc:
                up, detail = False, f"HTTP {exc.code}"
            except (OSError, urllib.error.URLError, ValueError) as exc:
                up, detail = False, str(exc)
            elapsed = (time.monotonic() - started) * 1000
            print(f"{now} {'UP' if up else 'DOWN'} | {detail} | {elapsed:.0f} ms", flush=True)
            if a.interval == 0:
                return 0 if up else 1
            time.sleep(a.interval)
    except KeyboardInterrupt:
        return 130

if __name__ == "__main__":
    raise SystemExit(main())
