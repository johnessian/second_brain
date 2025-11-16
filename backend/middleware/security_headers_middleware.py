"""
Security Headers Middleware

Adds security headers to all HTTP responses to protect against common web vulnerabilities.

Security headers added:
- X-Content-Type-Options: Prevents MIME-sniffing attacks
- X-Frame-Options: Prevents clickjacking
- X-XSS-Protection: Enables browser XSS protection
- Strict-Transport-Security: Enforces HTTPS (in production)
- Content-Security-Policy: Prevents XSS and data injection attacks
- Referrer-Policy: Controls referrer information
- Permissions-Policy: Controls browser features

OWASP Coverage:
- Prevents XSS attacks (OWASP A03:2021 - Injection)
- Prevents clickjacking (OWASP A04:2021 - Insecure Design)
- Prevents MIME-sniffing (OWASP A05:2021 - Security Misconfiguration)
"""

import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Adds security headers to all HTTP responses.

    These headers protect against common web vulnerabilities including
    XSS, clickjacking, MIME-sniffing, and other attack vectors.
    """

    def __init__(self, app, enable_hsts: bool = False):
        """
        Initialize security headers middleware.

        Args:
            app: FastAPI application
            enable_hsts: Enable HTTP Strict Transport Security (only in production with HTTPS)
        """
        super().__init__(app)
        self.enable_hsts = enable_hsts

    async def dispatch(self, request: Request, call_next) -> Response:
        """
        Add security headers to response.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/route handler

        Returns:
            Response with security headers added
        """
        # Process request
        response = await call_next(request)

        # Add security headers
        # Prevent MIME-sniffing attacks
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Prevent clickjacking by not allowing the page to be embedded in frames
        # DENY: page cannot be displayed in a frame
        # Alternative: SAMEORIGIN (allow framing only from same origin)
        response.headers["X-Frame-Options"] = "DENY"

        # Enable browser's XSS protection
        # 1; mode=block: Enable XSS filtering and block the page if attack detected
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Content Security Policy
        # Restricts sources of content (scripts, styles, etc.)
        # This is a restrictive policy that only allows same-origin content
        csp_directives = [
            "default-src 'self'",  # Only load resources from same origin
            "script-src 'self'",  # Only load scripts from same origin
            "style-src 'self' 'unsafe-inline'",  # Allow inline styles (for frontend frameworks)
            "img-src 'self' data: https:",  # Allow images from same origin, data URIs, and HTTPS
            "font-src 'self' data:",  # Allow fonts from same origin and data URIs
            "connect-src 'self'",  # Only allow AJAX/WebSocket to same origin
            "frame-ancestors 'none'",  # Don't allow embedding (same as X-Frame-Options: DENY)
            "base-uri 'self'",  # Restrict base URL
            "form-action 'self'",  # Only allow form submissions to same origin
        ]
        response.headers["Content-Security-Policy"] = "; ".join(csp_directives)

        # Referrer Policy
        # Controls how much referrer information is sent
        # no-referrer-when-downgrade: Send full URL when HTTPS->HTTPS, nothing when HTTPS->HTTP
        response.headers["Referrer-Policy"] = "no-referrer-when-downgrade"

        # Permissions Policy (formerly Feature-Policy)
        # Controls which browser features can be used
        permissions_policy_directives = [
            "geolocation=()",  # Disable geolocation
            "microphone=()",  # Disable microphone
            "camera=()",  # Disable camera
            "payment=()",  # Disable payment APIs
            "usb=()",  # Disable USB
            "magnetometer=()",  # Disable magnetometer
            "gyroscope=()",  # Disable gyroscope
            "accelerometer=()",  # Disable accelerometer
        ]
        response.headers["Permissions-Policy"] = ", ".join(permissions_policy_directives)

        # HTTP Strict Transport Security (HSTS)
        # Only enable in production with HTTPS
        # This forces browsers to always use HTTPS
        if self.enable_hsts:
            # max-age=31536000: 1 year
            # includeSubDomains: Apply to all subdomains
            # preload: Allow inclusion in browser HSTS preload lists
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        # X-Permitted-Cross-Domain-Policies
        # Prevents Adobe Flash and PDF from loading data from the domain
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"

        return response
