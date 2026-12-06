import ssl
import socket
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from scraper.robots import load_robots_for_url
from scraper.fetching import fetch_html, fetch_limited
from scraper.security import normalize_http_url, validate_public_url, validate_redirect
from scraper.parsing import find_css_references, same_origin
from scraper.diagnostics import append_debug_entry
from scraper.formatting import format_css, format_html, format_javascript
from scraper.security import scan_sensitive_text
from scraper.saving import integrity_record, write_manifest


PUBLIC_DNS_RESULT = [
    (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))
]


class URLHandlingTests(unittest.TestCase):
    def test_manifest_integrity_records_redact_query_parameters(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manifest_path = Path(temporary_directory) / "manifest.json"
            record = integrity_record(
                "https://example.com/app.js?token=private",
                "js",
                b"function test(){return true;}\n",
            )
            write_manifest(
                manifest_path,
                "https://example.com/?secret=private",
                ["https://example.com/app.js?token=private"],
                records=[record],
            )
            manifest_text = manifest_path.read_text(encoding="utf-8")
            manifest = json.loads(manifest_text)
            self.assertNotIn("private", manifest_text)
            self.assertEqual(manifest["integrity_records"][0]["sha256"], record["sha256"])
            self.assertEqual(manifest["integrity_records"][0]["bytes"], 30)

    def test_javascript_formatter_keeps_strings_and_spreads_code(self) -> None:
        source = 'const text="a;b{c}";// keep this comment\nfunction hello(){if(text){return text;}else{return "";}}'
        formatted = format_javascript(source)
        self.assertIn('"a;b{c}"', formatted)
        self.assertIn("\n", formatted)
        self.assertIn("function hello()", formatted)

    def test_html_formatter_removes_executable_content(self) -> None:
        html = (
            '<main onclick="alert(1)">Hello<script>alert(2)</script>'
            '<a href="javascript:alert(3)">link</a>'
            '<iframe src="https://example.com"></iframe></main>'
        )
        formatted = format_html(html)
        self.assertNotIn("<script", formatted.lower())
        self.assertNotIn("<iframe", formatted.lower())
        self.assertNotIn("onclick", formatted.lower())
        self.assertNotIn("javascript:", formatted.lower())

    def test_css_and_secret_helpers_are_safe(self) -> None:
        css = format_css(".card{color:red;background:url('a;b.png')}")
        self.assertIn("{\n", css)
        self.assertIn("url('a;b.png')", css)
        findings = scan_sensitive_text(
            "Authorization: Bearer abcdefghijklmnop; "
            "-----BEGIN PRIVATE KEY-----"
        )
        self.assertIn("private_key", findings)
        self.assertIn("bearer_token", findings)

    def test_secret_scanner_detects_common_hosted_service_tokens(self) -> None:
        findings = scan_sensitive_text(
            "github=ghp_" + ("A" * 36) + " google=AIza" + ("B" * 30)
        )
        self.assertIn("github_token", findings)
        self.assertIn("google_api_key", findings)

    def test_css_references_include_url_and_import(self) -> None:
        css = '@import "theme.css"; .logo { background: url("../logo.png"); }'
        references = find_css_references(
            css,
            "https://example.com/css/main.css",
        )
        self.assertIn("https://example.com/css/theme.css", references)
        self.assertIn("https://example.com/logo.png", references)

    def test_same_origin_treats_default_https_port_as_equivalent(self) -> None:
        self.assertTrue(
            same_origin(
                "https://example.com/page",
                "https://example.com:443/other",
            )
        )

    def test_same_origin_rejects_apex_www_mismatch(self) -> None:
        self.assertFalse(
            same_origin(
                "https://example.com/page",
                "https://www.example.com/other",
            )
        )
    def test_redirect_allows_www_apex_variant_on_same_scheme(self) -> None:
        with patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT):
            redirected = validate_redirect(
                "https://example.com/",
                "https://www.example.com/robots.txt",
            )
        self.assertEqual(redirected, "https://www.example.com/robots.txt")

    def test_redirect_still_rejects_an_unrelated_host(self) -> None:
        with patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT):
            with self.assertRaisesRegex(ValueError, "Cross-origin"):
                validate_redirect(
                    "https://example.com/",
                    "https://unrelated.example.net/robots.txt",
                )
    def test_bare_host_defaults_to_https(self) -> None:
        self.assertEqual(
            normalize_http_url(" example.com/docs "),
            "https://example.com/docs",
        )

    def test_explicit_and_protocol_relative_schemes_are_preserved(self) -> None:
        self.assertEqual(normalize_http_url("http://example.com"), "http://example.com/")
        self.assertEqual(normalize_http_url("//example.com/docs"), "https://example.com/docs")

    def test_rejects_unsupported_schemes_and_credentials(self) -> None:
        for value in ("ftp://example.com/file", "https://user:pass@example.com"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_http_url(value)

    def test_rejects_private_dns_results(self) -> None:
        dns_result = PUBLIC_DNS_RESULT + [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.10", 0))
        ]
        with patch("scraper.security.socket.getaddrinfo", return_value=dns_result):
            with self.assertRaisesRegex(ValueError, "private or special-use"):
                validate_public_url("https://example.com")

    def test_http_fallback_only_after_https_connection_failure(self) -> None:
        requested_schemes: list[str] = []

        def respond(request: httpx.Request) -> httpx.Response:
            requested_schemes.append(request.url.scheme)
            if request.url.scheme == "https":
                raise httpx.ConnectError("TLS endpoint unavailable", request=request)
            return httpx.Response(404, request=request)

        with (
            patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT),
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
        ):
            final_url, parser, downgraded = load_robots_for_url(
                client,
                normalize_http_url("example.com/page"),
            )

        self.assertEqual(requested_schemes, ["https", "http"])
        self.assertEqual(final_url, "http://example.com/page")
        self.assertTrue(downgraded)
        self.assertTrue(parser.can_fetch("*", final_url))

    def test_http_errors_do_not_trigger_scheme_downgrade(self) -> None:
        requested_schemes: list[str] = []

        def respond(request: httpx.Request) -> httpx.Response:
            requested_schemes.append(request.url.scheme)
            return httpx.Response(403, request=request)

        with (
            patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT),
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
        ):
            with self.assertRaises(httpx.HTTPStatusError):
                load_robots_for_url(client, "https://example.com/page")

        self.assertEqual(requested_schemes, ["https"])

    def test_explicit_https_never_downgrades(self) -> None:
        requested_schemes: list[str] = []

        def respond(request: httpx.Request) -> httpx.Response:
            requested_schemes.append(request.url.scheme)
            raise httpx.ConnectError("connection unavailable", request=request)

        with (
            patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT),
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
        ):
            with self.assertRaises(httpx.ConnectError):
                load_robots_for_url(
                    client,
                    "https://example.com/page",
                    allow_http_fallback=False,
                )

        self.assertEqual(requested_schemes, ["https"])

    def test_certificate_error_never_downgrades(self) -> None:
        requested_schemes: list[str] = []

        def respond(request: httpx.Request) -> httpx.Response:
            requested_schemes.append(request.url.scheme)
            cause = ssl.SSLCertVerificationError("certificate verification failed")
            raise httpx.ConnectError("TLS certificate verification failed", request=request) from cause

        with (
            patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT),
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
        ):
            with self.assertRaises(httpx.ConnectError):
                load_robots_for_url(client, "https://example.com/page")

        self.assertEqual(requested_schemes, ["https"])

    def test_downloader_enforces_response_byte_limit(self) -> None:
        def respond(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"oversized", request=request)

        with (
            patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT),
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
        ):
            with self.assertRaisesRegex(ValueError, "byte limit"):
                fetch_limited(
                    client,
                    "https://example.com/file.css",
                    max_bytes=4,
                    retries=0,
                )

    def test_downloader_rejects_redirect_to_private_address(self) -> None:
        def respond(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                302,
                headers={"Location": "http://example.com/admin"},
                request=request,
            )

        private_dns_result = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))
        ]
        with (
            patch(
                "scraper.security.socket.getaddrinfo",
                side_effect=[PUBLIC_DNS_RESULT, private_dns_result],
            ),
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
        ):
            with self.assertRaisesRegex(ValueError, "private or special-use"):
                fetch_limited(
                    client,
                    "https://example.com/file.css",
                    retries=0,
                )

    def test_html_fetch_rejects_unrelated_redirect(self) -> None:
        def respond(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                302,
                headers={"Location": "https://unrelated.example.net/page"},
                request=request,
            )

        with (
            patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT),
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
        ):
            with self.assertRaisesRegex(ValueError, "Cross-origin"):
                fetch_html(client, "https://example.com/page")

    def test_normalizer_rejects_oversized_and_invalid_host_urls(self) -> None:
        for value in ("https://example.com/" + ("x" * 2048), "https://bad host.example/"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_http_url(value)

    def test_diagnostics_redact_queries_credentials_and_local_paths(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            debug_log = Path(temporary_directory) / "debug.txt"
            error = RuntimeError(
                "https://example.com/private?token=abc "
                "Authorization=Bearer-secret "
                "C:\\Users\\private-user\\project\\file.py"
            )
            append_debug_entry(
                debug_log,
                "test",
                "https://example.com/private?password=hidden",
                error,
            )
            text = debug_log.read_text(encoding="utf-8")
            self.assertNotIn("token=abc", text)
            self.assertNotIn("password=hidden", text)
            self.assertNotIn("Bearer-secret", text)
            self.assertNotIn("C:\\Users", text)

    def test_broken_brotli_retries_as_identity_and_logs_error(self) -> None:
        requested_encodings: list[str] = []

        def respond(request: httpx.Request) -> httpx.Response:
            encoding = request.headers.get("accept-encoding", "")
            requested_encodings.append(encoding)
            if encoding == "identity":
                return httpx.Response(200, content=b"body{}", request=request)
            return httpx.Response(
                200,
                headers={"Content-Encoding": "br"},
                content=b"invalid brotli stream",
                request=request,
            )

        with TemporaryDirectory() as temporary_directory:
            debug_log = Path(temporary_directory) / "debug.txt"
            with (
                patch("scraper.security.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT),
                httpx.Client(transport=httpx.MockTransport(respond)) as client,
            ):
                response = fetch_limited(
                    client,
                    "https://example.com/style.css?token=private",
                    retries=0,
                    debug_log=debug_log,
                )

            self.assertEqual(response.content, b"body{}")
            self.assertEqual(requested_encodings[-1], "identity")
            self.assertTrue(debug_log.exists())
            logged_text = debug_log.read_text(encoding="utf-8")
            self.assertIn("DecodingError", logged_text)
            self.assertIn("retrying without compression", logged_text)
            self.assertNotIn("private", logged_text)


if __name__ == "__main__":
    unittest.main()
