"""Exercise the real localhost entry point with a disposable Chromium context."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright, expect


def check(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(10000)
    page.goto(url)
    locate = page.locator

    def snapshot():
        with page.expect_download() as download:
            locate("#export").click()
        return json.loads(download.value.path().read_text())

    def find(name):
        locate("#search").fill(name)
        locate("#search").press("Enter")
        expect(locate(".nodeName")).to_have_text(name)

    expect(locate(".core")).to_have_count(74)
    original = snapshot()
    assert len(original["edges"]) == 144
    page.reload()
    expect(locate(".core")).to_have_count(74)
    assert original == snapshot()
    locate('#map [aria-label="Lyra"]').click()
    expect(locate(".nodeName")).to_have_text("Lyra")
    locate("#plus").click()
    expect(locate("#reset")).to_have_text("125%")
    locate("#fit").click()
    locate("#labels").click()
    expect(locate("#map text")).to_have_count(0)
    locate("#labels").click()
    locate('[data-mode="ego"]').click()
    ego = snapshot()
    assert len(ego["nodes"]) == 10 and ego["view"]["hops"] == 1
    locate("#context button").click()
    assert len(snapshot()["nodes"]) > 10
    locate("#legend button").first.click()
    assert all(n["community"] == 1 for n in snapshot()["nodes"])
    locate("#dataset").click()
    locate("#borders").click()
    expect(locate(".core")).to_have_count(49)
    locate("#import").click()
    locate("#edges").fill("A,A")
    locate(".submit").click()
    expect(locate("#error")).to_contain_text("self-links")
    expect(locate(".core")).to_have_count(49)
    locate("#file").set_input_files(
        dict(
            name="routes.csv",
            mimeType="text/csv",
            buffer=b"source,target\nA,B\nB,C\nC,D\nX,Y\nB,A",
        )
    )
    expect(locate("#filename")).to_have_text("routes.csv")
    locate("#remember").check()
    locate(".submit").click()
    expect(locate(".core")).to_have_count(6)
    page.reload()
    expect(locate("#name")).to_have_text("routes.csv")
    locate("#sort").select_option("betweenness")
    find("A")
    locate('[data-mode="path"]').click()
    find("D")
    expect(locate("#context")).to_contain_text("3 hops")
    result = snapshot()
    assert result["view"]["path"]["nodes"] == list("ABCD")
    assert len(result["edges"]) == 3 and result["fullGraph"]["components"] == 2
    assert result["fullGraph"]["duplicates"] == 1
    locate("#context button").click()
    find("X")
    expect(locate("#context")).to_contain_text("No path")
    locate("#help").click()
    locate("#forget").click()
    page.reload()
    expect(locate(".core")).to_have_count(74)
    page.set_viewport_size(dict(width=390, height=844))
    assert page.evaluate("document.documentElement.scrollWidth") == 390
    locate("#import").click()
    locate("#edges").fill("\n".join(f"{i} {i + 1}" for i in range(1200)))
    locate(".submit").click()
    expect(locate(".core")).to_have_count(120)
    expect(locate("#metrics")).to_contain_text("est.")
    find("1")
    locate('[data-mode="path"]').click()
    find("1200")
    result = snapshot()
    assert len(result["view"]["path"]["nodes"]) == 1200 and result["view"]["truncated"]
    assert result["fullGraph"]["betweenness_sources"] == 24
    assert not errors, errors


if __name__ == "__main__":
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    server = subprocess.Popen([sys.executable, "-m", "weft", "--port", str(port)])
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(url, timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("Local app didn't start")
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=os.environ.get("CHROMIUM") or shutil.which("chromium")
            )
            check(browser.new_page(viewport=dict(width=1366, height=850)))
            print("Browser workflow passed on Chromium", browser.version)
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
