#!/usr/bin/env python3
"""Low-impact passive HTTP/TLS review for explicitly scoped TESLATOTO domains."""
import argparse, datetime as dt, json, os, re, socket, ssl, sys
import urllib.error, urllib.parse, urllib.request

ALLOWED_HOSTS = {"teslatoto-id.com", "teslatotogcr.com"}
PATHS = ("/", "/robots.txt", "/sitemap.xml")
TIMEOUT = 8
MAX_BODY = 512_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def validate_url(raw):
    p = urllib.parse.urlsplit(raw)
    host = (p.hostname or "").lower().rstrip(".")
    if p.scheme != "https" or host not in ALLOWED_HOSTS:
        raise ValueError("Hanya HTTPS pada domain allowlist yang diizinkan.")
    if p.username or p.password:
        raise ValueError("URL tidak boleh berisi kredensial.")
    return p

def dns_lookup(host):
    try:
        rows = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        return sorted({r[4][0] for r in rows})
    except Exception as exc:
        return {"error": type(exc).__name__ + ": " + str(exc)[:160]}

def tls_check(host):
    result = {"host": host, "verified": False}
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=TIMEOUT) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as s:
                cert = s.getpeercert()
                result["verified"] = True
                result["tls_version"] = s.version()
                result["cipher"] = s.cipher()[0] if s.cipher() else None
                result["not_after"] = cert.get("notAfter")
                if cert.get("notAfter"):
                    expires = dt.datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=dt.timezone.utc)
                    result["days_until_expiry"] = (expires - dt.datetime.now(dt.timezone.utc)).days
    except Exception as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)[:160]
    return result

def request_once(url, depth=0):
    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "KatsuCode-PassiveAudit/1.0", "Accept": "*/*"}, method="GET")
    try:
        response = opener.open(req, timeout=TIMEOUT)
    except urllib.error.HTTPError as exc:
        response = exc
    except Exception as exc:
        return {"url": url, "error": type(exc).__name__ + ": " + str(exc)[:160]}
    status = getattr(response, "status", response.code)
    cookie_headers = response.headers.get_all("Set-Cookie") or []
    cookie_attributes = []
    for raw_cookie in cookie_headers:
        parts = [part.strip() for part in raw_cookie.split(";")[1:]]
        cookie_attributes.append([part.split("=", 1)[0].lower() for part in parts])
    headers = {k.lower(): v for k, v in response.headers.items() if k.lower() != "set-cookie"}
    location = headers.get("location")
    body = b""
    if status not in (301, 302, 303, 307, 308):
        try:
            body = response.read(MAX_BODY + 1)
        except Exception:
            pass
    response.close()
    result = {"url": url, "status": status, "headers": headers, "set_cookie_attributes": cookie_attributes}
    if len(body) > MAX_BODY:
        result["body_truncated"] = True
        body = body[:MAX_BODY]
    if location:
        target = urllib.parse.urljoin(url, location)
        p = urllib.parse.urlsplit(target)
        host = (p.hostname or "").lower().rstrip(".")
        result["redirect_location"] = target
        result["redirect_allowed"] = p.scheme == "https" and host in ALLOWED_HOSTS
        if result["redirect_allowed"] and depth < 2:
            result["redirect_result"] = request_once(target, depth + 1)
        elif result["redirect_allowed"]:
            result["redirect_note"] = "Batas dua redirect tercapai."
        else:
            result["redirect_note"] = "Redirect tidak diikuti karena di luar allowlist."
    if url.endswith("/sitemap.xml") and body:
        result["sitemap_url_count"] = len(re.findall(rb"<(?:[a-z]+:)?loc\s*>", body, re.I))
    if url.endswith("/robots.txt") and body:
        result["robots_lines"] = len(body.splitlines())
    result["body_bytes_read"] = len(body)
    return result

def cookie_findings(cookie_attributes):
    findings = []
    for index, attrs_list in enumerate(cookie_attributes, start=1):
        attrs = set(attrs_list)
        for name in ("secure", "httponly", "samesite"):
            if name not in attrs:
                findings.append("Cookie ke-" + str(index) + " tidak memuat atribut " + name)
    return findings

def analyze(results):
    findings = []
    home = next((x for x in results if x.get("url", "").endswith("/")), {})
    h = home.get("headers", {})
    checks = [
        ("strict-transport-security", "HSTS tidak terlihat pada respons utama."),
        ("content-security-policy", "Content-Security-Policy tidak terlihat pada respons utama."),
        ("x-content-type-options", "X-Content-Type-Options tidak terlihat pada respons utama."),
        ("referrer-policy", "Referrer-Policy tidak terlihat pada respons utama."),
        ("permissions-policy", "Permissions-Policy tidak terlihat pada respons utama."),
    ]
    for key, msg in checks:
        if key not in h:
            findings.append({"severity": "INFO", "item": msg, "evidence": "Header tidak ditemukan pada respons yang diamati."})
    if "x-frame-options" not in h and "frame-ancestors" not in h.get("content-security-policy", "").lower():
        findings.append({"severity": "INFO", "item": "Perlindungan framing tidak terlihat.", "evidence": "X-Frame-Options dan CSP frame-ancestors tidak ditemukan."})
    if h.get("access-control-allow-origin") == "*":
        findings.append({"severity": "REVIEW", "item": "CORS mengizinkan origin wildcard.", "evidence": "Access-Control-Allow-Origin: *; dampak bergantung pada endpoint."})
    for item in cookie_findings(home.get("set_cookie_attributes", [])):
        findings.append({"severity": "REVIEW", "item": item, "evidence": "Atribut cookie diperiksa tanpa menyimpan nilai cookie."})
    return findings

def main():
    ap = argparse.ArgumentParser(description="Audit pasif HTTP/TLS dengan batas domain dan request tetap.")
    ap.add_argument("--url", default="https://teslatoto-id.com", help="Target HTTPS yang masuk allowlist.")
    args = ap.parse_args()
    try:
        parsed = validate_url(args.url)
    except ValueError as exc:
        print("[DITOLAK]", exc)
        return 2
    print("KATSUCode PASSIVE AUDIT")
    print("Target:", parsed.hostname)
    print("Mode: GET terbatas ke /, /robots.txt, /sitemap.xml; tanpa eksploitasi.")
    if input("Ketik IZIN untuk mengonfirmasi otorisasi dan batas pengujian: ").strip() != "IZIN":
        print("Dibatalkan.")
        return 1
    host = parsed.hostname
    print("[1/3] DNS...")
    dns = dns_lookup(host)
    print("[2/3] TLS...")
    tls = tls_check(host)
    print("[3/3] HTTP...")
    base = "https://" + host
    results = []
    for path in PATHS:
        print("  GET", path)
        results.append(request_once(base + path))
    report = {
        "tool": "KatsuCode Passive Audit",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "target": host,
        "scope": {"allowed_hosts": sorted(ALLOWED_HOSTS), "paths": list(PATHS), "method": "GET", "max_body_bytes": MAX_BODY},
        "dns": dns, "tls": tls, "http": results, "findings": analyze(results),
        "limitations": [
            "Tidak mengakses database secara langsung.",
            "Tidak melakukan login, fuzzing, brute force, SQLi payload, atau perubahan data.",
            "Header yang tidak terlihat bukan bukti otomatis adanya kerentanan.",
            "Hasil perlu diverifikasi administrator dan diuji lebih lanjut di staging."
        ]
    }
    os.makedirs("reports", exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join("reports", "audit-" + stamp + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("\nLaporan:", path)
    print("Observasi:", len(report["findings"]))
    for finding in report["findings"]:
        print("-", finding["severity"], finding["item"])
    print("Ini audit pasif; bukan bukti kerentanan database.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
