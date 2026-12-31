"""Official advisory domain allowlist validator (exact host or true subdomain only).

Verified official domains (as checked during architecture review):
- *.gov.in (IMD, UP horticulture/procurement, etc.)
- *.icar.gov.in (e.g., cpri.icar.gov.in)
- *.csauk.ac.in (AMFU Kanpur / CSA University)
- iiwbr.org.in (ICAR-IIWBR — Indian Institute of Wheat & Barley Research)
- icar-crri.in (ICAR-NRRI / CRRI — National Rice Research Institute)
"""

from urllib.parse import urlparse

ALLOWED_SUFFIXES = (
    ".gov.in",
    ".icar.gov.in",
    ".csauk.ac.in",
)

ALLOWED_EXACT_OR_SUBDOMAIN = (
    "csauk.ac.in",
    "iiwbr.org.in",
    "icar-crri.in",
)


def is_allowed_advisory_url(url: str) -> bool:
    """Return True strictly when URL uses https/http and matches an approved official domain."""
    if not url:
        return False
    try:
        parsed = urlparse(url.strip())
    except Exception:
        return False

    if parsed.scheme not in {"https", "http"}:
        return False

    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        return False

    for domain in ALLOWED_EXACT_OR_SUBDOMAIN:
        if host == domain or host.endswith(f".{domain}"):
            return True

    for suffix in ALLOWED_SUFFIXES:
        # Must be a true subdomain (e.g., foo.gov.in, NOT evil-gov.in)
        if host.endswith(suffix) and len(host) > len(suffix):
            return True

    return False
