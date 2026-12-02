"""Verify the visible startup deck after migration failure and intentional removal."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *unused):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--chromium", default="/tmp/chromium")
    args = parser.parse_args()
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(QuietHandler, directory=args.page.parent)
    )
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    key = "flex-lab-r12-workspace-1"
    seats = [
        "existing-" + item
        for item in ("head", "tips", "tip_holder", "deep96", "flat96")
    ]
    cases = {
        "invalid saved mount": {
            "version": 1,
            "removed": ["existing-deep96"],
            "placed": [
                {"id": "old", "assetId": "missing-from-old-catalog", "targetId": "B1"}
            ],
        },
        "intentionally cleared deck": {"version": 1, "removed": seats, "placed": []},
    }
    results = {}
    try:
        with sync_playwright() as pw:
            with pw.chromium.launch(
                executable_path=args.chromium,
                args=[
                    "--no-sandbox",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--disable-dev-shm-usage",
                ],
            ) as browser:
                for name, saved in cases.items():
                    ctx = browser.new_context(
                        viewport={"width": 700, "height": 440}, device_scale_factor=0.40
                    )
                    ctx.add_init_script(
                        "localStorage.setItem("
                        + json.dumps(key)
                        + ","
                        + json.dumps(json.dumps(saved))
                        + ")"
                    )
                    page = ctx.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(
                        f"http://127.0.0.1:{server.server_port}/{args.page.name}",
                        wait_until="domcontentloaded",
                    )
                    page.wait_for_function(
                        "window.flexReview && (flexReview.state().ready || flexReview.state().failed)",
                        timeout=240000,
                    )
                    state = page.evaluate("flexReview.state()")
                    persisted = page.evaluate(
                        "key=>JSON.parse(localStorage.getItem(key))", key
                    )
                    assert state["ready"] and not errors, (name, errors)
                    if name == "invalid saved mount":
                        assert not persisted["removed"] and len(state["placed"]) == 8
                        assert sorted(
                            r["assetId"] for r in persisted["placed"]
                        ) == sorted(
                            [
                                "R03/modules/flex_heater_shaker_module_v1_left",
                                "R04/shaker/opentrons_96_deep_well_adapter",
                                "R03/stacker/flex_stacker_gen1",
                            ]
                        )
                    else:
                        assert not state["placed"] and set(persisted["removed"]) == set(
                            seats
                        )
                    results[name] = {
                        "totalInstalled": len(state["placed"]),
                        "saved": persisted,
                        "pageErrors": errors,
                    }
                    print(name, len(state["placed"]), flush=True)
                    ctx.close()
    finally:
        server.shutdown()
        server.server_close()
    args.report.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
