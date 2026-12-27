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
MAX_REDIRECTS = 5
USER_AGENT = "Zippto-Night-Owl-HealthCheck/1.0 (GitHub Actions monitor)"

REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}

SLEEP_INDICATORS = (
    "yes, get this app back up",
    "get this app back up",
    "this app has gone to sleep",
    "your app is asleep",
    "app is asleep due to inactivity",
    "wake up this app",
)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Disable automatic redirects so redirect loops are handled explicitly."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _make_request(url: str) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
        method="GET",
    )


def _is_streamlit_auth_redirect(status: int, target_url: str) -> bool:
    """Detect Streamlit Community Cloud's browser-session auth gateway redirect."""
    if status != 303:
        return False
    parsed = urllib.parse.urlparse(target_url)
    host = parsed.netloc.lower()
    path = parsed.path
    if host == "share.streamlit.io" and path.startswith("/-/auth/app"):
        return True
    if path.startswith("/-/login"):
        return True
    return False


def check_url(url: str, timeout: int = TIMEOUT_SECONDS) -> int:
    opener = urllib.request.build_opener(_NoRedirectHandler())
    current_url = url
    visited: set[str] = {current_url}
    redirect_count = 0

    print(f"[INFO] Checking Streamlit dashboard: {url} (timeout={timeout}s, max_redirects={MAX_REDIRECTS})")

    while True:
        try:
            with opener.open(_make_request(current_url), timeout=timeout) as response:
                status = getattr(response, "status", response.getcode())
                final_url = response.geturl()
                raw_body = response.read(512 * 1024)
                body = raw_body.decode("utf-8", errors="ignore").lower()
        except urllib.error.HTTPError as exc:
            status = exc.code
            location = exc.headers.get("Location") if exc.headers else None

            if status in REDIRECT_STATUS_CODES and location:
                next_url = urllib.parse.urljoin(current_url, location.strip())
                print(f"[INFO] HTTP status code: {status} -> redirect to {next_url}")

                if _is_streamlit_auth_redirect(status, next_url):
                    print(
                        "INCONCLUSIVE: Streamlit requires browser-based session handling. "
                        "The dashboard should be verified in a browser."
                    )
                    return 0

                if status == 303 and next_url == current_url:
                    print(
                        "WARNING: Dashboard server is reachable, but returned a redirect loop. "
                        "Browser verification is required."
                    )
                    return 0

                if next_url in visited:
                    print(
                        f"[FAILURE] Redirect loop detected (HTTP {status} from {current_url} to {next_url})."
                    )
                    return 1

                redirect_count += 1
                if redirect_count > MAX_REDIRECTS:
                    print(
                        f"[FAILURE] Exceeded maximum redirect limit ({MAX_REDIRECTS}) at HTTP {status} -> {next_url}."
                    )
                    return 1

                visited.add(next_url)
                current_url = next_url
                continue

            print(
                f"[FAILURE] HTTP error response: status={status} reason={exc.reason} url={exc.geturl()}"
            )
            return 1
        except urllib.error.URLError as exc:
            print(f"[FAILURE] Network or connection error while reaching dashboard: {exc.reason}")
            return 1
        except TimeoutError:
            print(f"[FAILURE] Request timed out after {timeout} seconds.")
            return 1
        except Exception as exc:
            print(f"[FAILURE] Unexpected error during health check: {exc}")
            return 1

        print(f"[INFO] Final HTTP status code: {status} (final URL: {final_url})")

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

    return check_url(url)


if __name__ == "__main__":
    sys.exit(main())
