"""Check the published project in an anonymous browser with and without WebGL."""

import argparse
import json
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright


def verify(root, executable):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=executable,
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                  "--disable-dev-shm-usage", "--disable-gpu-watchdog"],
        )
        errors = []
        fallback = browser.new_page()
        fallback.on("pageerror", lambda err: errors.append(str(err)))
        fallback.add_init_script("""const getContext = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function(type, ...args) {
                return type.includes('webgl') ? null : getContext.call(this, type, ...args);
            };""")
        assert fallback.goto(root).ok
        fallback.get_by_role("status").filter(has_text="WebGL 2").wait_for()
        link = fallback.locator('a[href="./flex-lab/"]')
        assert link.is_visible()
        lab = urljoin(fallback.url, link.get_attribute("href"))
        fallback.close()

        scene = browser.new_page(viewport={"width": 850, "height": 520})
        scene.on("pageerror", lambda err: errors.append(str(err)))
        scene.on("response", lambda res: errors.append(f"{res.status} {res.url}") if res.status >= 400 else None)
        models = set()
        scene.on("request", lambda req: models.add(req.url) if req.url.endswith(".glb") else None)
        assert scene.goto(lab, wait_until="domcontentloaded", timeout=120000).ok
        scene.wait_for_function("""window.flexReview?.state().ready &&
            document.querySelector('#startup').hidden""", timeout=240000)
        state = scene.evaluate("""() => {
            const {mode, calls, count} = flexReview.state();
            return {mode, drawCalls: calls, catalogEntries: count};
        }""")
        assert state["mode"] == "walk" and state["drawCalls"] > 0 and state["catalogEntries"] > 0, state
        assert any(url.endswith("/models/room.glb") for url in models), models
        scene.locator("#deckHudOpen").click()
        scene.locator("#deckHud[open]").wait_for()
        assert not errors, errors
        print(json.dumps({**state, "lab": lab, "initialModels": len(models),
                          "deckDialogOpened": True, "rootFallbackVisible": True}), flush=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("--chromium")
    args = parser.parse_args()
    verify(args.root, args.chromium)
