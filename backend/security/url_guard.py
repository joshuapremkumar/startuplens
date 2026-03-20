"""
StartupLens — SSRF URL Guard (RISK-03).

Blocks all private/internal network addresses before any HTTP fetch.
Covers: RFC 1918, loopback, link-local, cloud metadata endpoints.
"""

import ipaddress
import re
import socket
from urllib.parse import urlparse

# Blocked IP ranges (RFC 1918 + special-purpose)
_BLOCKED_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),       # RFC 1918
    ipaddress.ip_network("172.16.0.0/12"),     # RFC 1918
    ipaddress.ip_network("192.168.0.0/16"),    # RFC 1918
    ipaddress.ip_network("127.0.0.0/8"),       # Loopback
    ipaddress.ip_network("::1/128"),           # IPv6 loopback
    ipaddress.ip_network("169.254.0.0/16"),    # Link-local / AWS metadata
    ipaddress.ip_network("0.0.0.0/8"),         # "This" network
    ipaddress.ip_network("100.64.0.0/10"),     # Shared address space
    ipaddress.ip_network("fc00::/7"),          # IPv6 unique-local
    ipaddress.ip_network("fe80::/10"),         # IPv6 link-local
]

# Blocked hostnames (cloud metadata + internal)
_BLOCKED_HOSTNAMES = {
    "metadata.google.internal",
    "169.254.169.254",          # AWS/GCP/Azure IMDS
    "metadata.internal",
    "localhost",
    "0.0.0.0",
}

# Blocked URL schemes
_ALLOWED_SCHEMES = {"http", "https"}


class SSRFBlockedError(ValueError):
    """Raised when a URL is blocked by SSRF guard."""
    pass


def is_ip_blocked(ip_str: str) -> bool:
    """Return True if the IP address falls in a blocked range."""
    try:
        addr = ipaddress.ip_address(ip_str)
        return any(addr in net for net in _BLOCKED_NETWORKS)
    except ValueError:
        return True  # Unparseable IP — block it


def validate_url(url: str) -> str:
    """
    Validate a URL against SSRF rules.

    Raises SSRFBlockedError if the URL targets internal/private resources.
    Returns the original URL if safe.
    """
    if not url or not isinstance(url, str):
        raise SSRFBlockedError("URL must be a non-empty string.")

    parsed = urlparse(url.strip())

    # 1. Scheme check
    if parsed.scheme not in _ALLOWED_SCHEMES:
        raise SSRFBlockedError(
            f"URL scheme '{parsed.scheme}' is not allowed. Use http or https."
        )

    # 2. Hostname presence
    hostname = parsed.hostname
    if not hostname:
        raise SSRFBlockedError("URL has no valid hostname.")

    # 3. Blocked hostname literals
    if hostname.lower() in _BLOCKED_HOSTNAMES:
        raise SSRFBlockedError(f"Hostname '{hostname}' is blocked.")

    # 4. Direct IP address check (no DNS needed)
    try:
        addr = ipaddress.ip_address(hostname)
        if is_ip_blocked(str(addr)):
            raise SSRFBlockedError(
                f"IP address '{hostname}' targets a private/reserved range."
            )
    except ValueError:
        pass  # It's a domain name — proceed to DNS resolution

    # 5. DNS resolution + resolved IP check (DNS rebinding protection)
    try:
        resolved_ips = socket.getaddrinfo(hostname, None)
        for result in resolved_ips:
            resolved_ip = result[4][0]
            if is_ip_blocked(resolved_ip):
                raise SSRFBlockedError(
                    f"Domain '{hostname}' resolves to blocked IP '{resolved_ip}'."
                )
    except socket.gaierror:
        # Domain doesn't resolve — treat as blocked
        raise SSRFBlockedError(f"Domain '{hostname}' could not be resolved.")

    return url
