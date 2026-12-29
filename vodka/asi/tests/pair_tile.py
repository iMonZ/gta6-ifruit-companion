#!/usr/bin/env python3
"""Read one private in-game Android QR screenshot on stdin. Loopback QA only."""

import hashlib
import http.client
import json
import os
import ssl
import subprocess
import urllib.parse


def main():
    default = int(os.environ.get("IFRUIT_TEST_PHONE_PORT", "8768")) + 1000
    port = int(os.environ.get("IFRUIT_ANDROID_PORT") or default)
    host = "127.0.0.1"
    decoded = subprocess.check_output(["zbarimg", "--quiet", "--raw", "-"], timeout=10)
    link = urllib.parse.urlsplit(decoded.decode().strip())
    assert (link.scheme, link.netloc) == ("ifruit", "pair")
    query = dict(urllib.parse.parse_qsl(link.query, strict_parsing=True))
    assert query["host"] == f"https://{host}:{port}"
    pem = ssl.get_server_certificate((host, port), timeout=5)
    cert = ssl.PEM_cert_to_DER_cert(pem)
    assert hashlib.sha256(cert).hexdigest() == query["cert"], "Wrong relay certificate"
    context = ssl.create_default_context(cadata=pem)

    def request(method, path, auth, expected):
        conn = http.client.HTTPSConnection(host, port, timeout=5, context=context)
        try:
            conn.connect()
            assert conn.sock.getpeercert(binary_form=True) == cert
            conn.request(method, path, headers={"Authorization": auth})
            response = conn.getresponse()
            assert response.status == expected, (path, response.status)
            return response.read()
        finally:
            conn.close()

    ticket = "Pair " + query["code"]
    creds = json.loads(request("POST", "/pair", ticket, 200))
    request("POST", "/pair", ticket, 403)
    auth = "Bearer " + creds["token"] + ":" + creds["pin"]
    status = json.loads(request("GET", "/api/status", auth, 200))
    assert status["game_hooked"] and status["android_tile"]
    print("In-game QR, pinned TLS, replay rejection and active Android tile passed")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    main()
