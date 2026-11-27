"""Снимает реальный сценарий Streamlit через headless Edge и CDP."""
from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
import os
import subprocess
import tempfile
import time

import requests
import websockets

ROOT = Path(__file__).resolve().parent.parent
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if os.name == "nt" else Path("/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
QUESTION = "Как создать новую ветку и сразу перейти на неё?"


async def main(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    temp_root = None if os.name == "nt" else "/mnt/c/Users/crazy/AppData/Local/Temp"
    with tempfile.TemporaryDirectory(
            prefix="rag-mentor-edge-", dir=temp_root, delete=False) as profile:
        profile_win = profile if os.name == "nt" else subprocess.check_output(
            ["wslpath", "-w", profile], text=True).strip()
        process = subprocess.Popen([
            str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
            "--no-default-browser-check", "--remote-debugging-port=9223",
            "--remote-allow-origins=*", f"--user-data-dir={profile_win}",
            "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            target = None
            last_error = None
            session = requests.Session()
            session.trust_env = False
            for _ in range(60):
                try:
                    targets = session.get("http://localhost:9223/json/list", timeout=1).json()
                    target = next(t for t in targets if t["type"] == "page")
                    break
                except Exception as exc:
                    last_error = exc
                    time.sleep(0.5)
            if target is None:
                raise RuntimeError(f"Headless Edge не запустился: {last_error}; код={process.poll()}")

            async with websockets.connect(target["webSocketDebuggerUrl"], max_size=50_000_000) as ws:
                seq = 0

                async def call(method: str, params: dict | None = None) -> dict:
                    nonlocal seq
                    seq += 1
                    current = seq
                    await ws.send(json.dumps({"id": current, "method": method,
                                              "params": params or {}}))
                    while True:
                        message = json.loads(await ws.recv())
                        if message.get("id") == current:
                            if "error" in message:
                                raise RuntimeError(message["error"])
                            return message.get("result", {})

                async def evaluate(expression: str) -> str:
                    result = await call("Runtime.evaluate", {
                        "expression": expression, "returnByValue": True,
                        "awaitPromise": True,
                    })
                    return str(result.get("result", {}).get("value", ""))

                async def wait_text(text: str, timeout: int = 90) -> None:
                    encoded = json.dumps(text, ensure_ascii=False)
                    for _ in range(timeout * 2):
                        if await evaluate(f"document.body.innerText.includes({encoded})") == "True":
                            return
                        await asyncio.sleep(0.5)
                    raise RuntimeError(f"Текст не появился: {text}")

                async def capture(name: str) -> None:
                    result = await call("Page.captureScreenshot", {
                        "format": "png", "captureBeyondViewport": False,
                    })
                    (output_dir / name).write_bytes(base64.b64decode(result["data"]))

                await call("Page.enable")
                await call("Runtime.enable")
                await call("Emulation.setDeviceMetricsOverride", {
                    "width": 1440, "height": 1000, "deviceScaleFactor": 1,
                    "mobile": False,
                })
                await call("Page.navigate", {"url": "http://localhost:8501/"})
                await wait_text("RAG-наставник", 60)
                for _ in range(60):
                    if await evaluate("Boolean(document.querySelector('textarea'))") == "True":
                        break
                    await asyncio.sleep(0.5)
                await capture("service_main.png")

                question_js = json.dumps(QUESTION, ensure_ascii=False)
                await evaluate(f"""(() => {{
                    const el = document.querySelector('textarea');
                    const setter = Object.getOwnPropertyDescriptor(
                        HTMLTextAreaElement.prototype, 'value').set;
                    setter.call(el, {question_js});
                    el.dispatchEvent(new Event('input', {{bubbles: true}}));
                    return el.value;
                }})()""")
                await asyncio.sleep(0.5)
                await evaluate("""(() => {
                    const button = document.querySelector(
                        'button[data-testid="stChatInputSubmitButton"]') ||
                        [...document.querySelectorAll('button')].find(
                            b => (b.getAttribute('aria-label') || b.textContent).includes('Send message'));
                    button.click();
                    return true;
                })()""")
                await wait_text("Источники", 120)
                await wait_text("git checkout", 30)
                await asyncio.sleep(1)
                await capture("service_answer.png")
                await evaluate("document.querySelector('summary').click(); 'ok'")
                await wait_text("03_Ветвление_в_Git.pdf", 15)
                await asyncio.sleep(1)
                await capture("service_source.png")
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("Использование: python scripts/capture_demo.py <каталог для PNG>")
    asyncio.run(main(Path(sys.argv[1]).resolve()))
