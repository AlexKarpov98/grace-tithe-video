"""Відеозвіт десятини на GitHub Actions (30.11.2026; src/tithevideo.ts, .github/workflows/tithe-video.yml).

Бере завдання в застосунку за квитком (x-grace-job), малює відео бібліотекою церкви TithingVideoMaker
(github.com/Allexik/TithingVideoMaker, тека TVM_DIR), шле файл прямо на Google Диск (адресу завантаження дає застосунок)
і каже застосунку, що готово, — той додає відео у файли пункту програми й надсилає медіа-команді.
Будь-яка помилка — застосунок отримує {error}, людина бачить «не вдалося» й може спробувати ще раз.
"""
import json
import os
import subprocess
import sys
import urllib.request

APP = os.environ["GRACE_URL"].rstrip("/")
JOB = os.environ["GRACE_JOB"]
TVM = os.environ.get("TVM_DIR", "tvm")
FPS = os.environ.get("TVM_FPS", "60")
OUT = os.path.abspath("tithe.mp4")


def call(method, path, body=None, timeout=60):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(APP + path, data=data, method=method,
                                 headers={"x-grace-job": JOB, "content-type": "application/json", "user-agent": "grace-tithe-video"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def fail(msg):
    print("ПОМИЛКА:", msg, file=sys.stderr)
    try:
        call("POST", "/ext/tithe-done", {"error": msg[:200]})
    except Exception as e:  # noqa: BLE001
        print("не вдалося повідомити застосунок:", e, file=sys.stderr)
    sys.exit(1)


def main():
    try:
        job = call("GET", "/ext/tithe-job")
    except Exception as e:  # noqa: BLE001 — квиток застарів чи завдання замінили новим: мовчки виходимо
        print("Завдання немає:", e)
        return
    print("Малюємо відео")
    cmd = [sys.executable, "main.py", "--target", str(job["target"]), "--collected", str(job["collected"]),
           "--month", str(job["month"]), "--output", OUT, "--fps", FPS, "--codec", "libx264", "--preset", "veryfast"]
    r = subprocess.run(cmd, cwd=TVM, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(OUT):
        print(r.stderr[-3000:], file=sys.stderr)
        fail("Бібліотека відео завершилась з помилкою: " + (r.stderr.strip().splitlines() or ["?"])[-1])
    size = os.path.getsize(OUT)
    print("Готово, МБ:", round(size / 1048576, 1))
    try:
        up = call("POST", "/ext/tithe-upload", {"size": size})
        with open(OUT, "rb") as f:
            req = urllib.request.Request(up["url"], data=f.read(), method="PUT",
                                         headers={"content-type": "video/mp4", "content-length": str(size)})
        with urllib.request.urlopen(req, timeout=600) as resp:
            file_id = json.loads(resp.read())["id"]
    except Exception as e:  # noqa: BLE001
        fail(f"Не вдалося завантажити відео на Google Диск: {e}")
    call("POST", "/ext/tithe-done", {"file_id": file_id})
    print("Відео в програмі:", file_id)


if __name__ == "__main__":
    main()
