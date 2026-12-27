"""Lightweight HTTP health check for the deployed Streamlit dashboard.

Uses only Python standard-library modules.
Reads the target URL from the STREAMLIT_APP_URL environment variable.
"""

from __future__ import annotations

import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT_SECONDS = 30
USER_AGENT = "Zippto-Night-Owl-HealthCheck/1.0 (GitHub Actions monitor)"

SLEEP_INDICATORS = (
    "yes, get this app back up",
    "get this app back up",
    "this app has gone to sleep",
    "your app is asleep",
    "app is asleep due to inactivity",
    "wake up this app",
)


def main() -> int:
    url = os.environ.get("STREAMLIT_APP_URL", "").strip()
    if not url:
        print(
            "[FAILURE] STREAMLIT_APP_URL environment variable is not set or is empty. "
            "Configure it in GitHub repository variables."
        )
        return 1

    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        print(
            f"[FAILURE] Invalid STREAMLIT_APP_URL: '{url}'. "
            "Expected a full http:// or https:// URL."
        )
        return 1

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
        method="GET",
    )

    print(f"[INFO] Checking Streamlit dashboard: {url} (timeout={TIMEOUT_SECONDS}s)")

    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status = getattr(response, "status", response.getcode())
            final_url = response.geturl()
            raw_body = response.read(512 * 1024)
            body = raw_body.decode("utf-8", errors="ignore").lower()
    except urllib.error.HTTPError as exc:
        print(f"[FAILURE] HTTP error response: status={exc.code} reason={exc.reason} url={exc.geturl()}")
        return 1
    except urllib.error.URLError as exc:
        print(f"[FAILURE] Network or connection error while reaching dashboard: {exc.reason}")
        return 1
    except TimeoutError:
        print(f"[FAILURE] Request timed out after {TIMEOUT_SECONDS} seconds.")
        return 1
    except Exception as exc:
        print(f"[FAILURE] Unexpected error during health check: {exc}")
        return 1

    print(f"[INFO] HTTP status code: {status} (final URL: {final_url})")

    if not (200 <= status < 300):
        print(f"[FAILURE] Unsuccessful HTTP status code: {status}")
        return 1

    matched = [phrase for phrase in SLEEP_INDICATORS if phrase in body]
    if matched:
        print(
            "[WARNING] Streamlit sleep-page indicator detected "
            f"({', '.join(repr(m) for m in matched)}). "
            "The app appears to be sleeping or waiting to wake up."
        )
        return 1

    print("[SUCCESS] Streamlit dashboard responded successfully with no sleep-page indicators detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
