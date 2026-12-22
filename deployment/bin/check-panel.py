"""Check the installed dashboard on a temporary loopback port without opening a browser."""

import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import requests

base = Path(__file__).resolve().parent
client = requests.Session()
client.trust_env = False
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
url = f"http://127.0.0.1:{port}/"
proc = subprocess.Popen(
    [sys.executable, "-B", str(base / "panel/server.py"), str(port)]
)
try:
    for _ in range(60):
        if proc.poll() is not None:
            raise SystemExit("管理台启动失败")
        try:
            html = client.get(url, timeout=3).text
            break
        except requests.ConnectionError:
            time.sleep(0.5)
    else:
        raise SystemExit("管理台启动超时")
    for asset in ("app.js", "style.css"):
        assert asset in html
        response = client.get(url + asset, timeout=3)
        assert response.status_code == 200 and response.content
    header = {"X-Panel": re.search(r'panel-token" content="([^"]+)"', html)[1]}
    assert client.get(url + "health", timeout=3).json()["app"] == "trendradar-panel"
    assert client.post(url + "api", json={"cmd": "state"}, timeout=5).status_code == 403
    result = client.post(
        url + "api", headers=header, json={"cmd": "state"}, timeout=60
    ).json()
    print(
        "Dashboard OK:",
        len(result["feeds"]),
        "feeds,",
        len(result["items"]),
        "unique links",
    )
    client.post(url + "api", headers=header, json={"cmd": "stop"}, timeout=5)
    proc.wait(timeout=5)
finally:
    if proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=5)
