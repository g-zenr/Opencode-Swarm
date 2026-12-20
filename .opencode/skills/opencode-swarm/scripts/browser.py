"""Drive a trusted static fixture from a feature map in isolated Chromium contexts."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

ORIGIN = "https://swarm.invalid/"
MIME = {".html": "text/html", ".css": "text/css", ".mjs": "text/javascript",
        ".js": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml",
        ".png": "image/png", ".woff2": "font/woff2"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_map(file):
    plan = json.loads(file.read_text(encoding="utf-8-sig"))
    require(set(plan) - {"visual", "accessibility"} == {"entry", "assets", "viewports", "steps"}, "invalid feature map")
    require(type(plan.get("accessibility", False)) is bool, "invalid accessibility option")
    for selector, properties in plan.get("visual", {}).items():
        require(selector and isinstance(properties, dict) and properties and
                all(isinstance(value, str) and value for value in properties.values()), "invalid CSS check")
    root = file.resolve().parent
    assets = {}
    for name in plan["assets"]:
        path = (root / name).resolve()
        require(path.is_relative_to(root) and re.fullmatch(r"[\w./-]+", name)
                and path.relative_to(root).as_posix() == name and path.suffix in MIME,
                "expected a relative static asset inside the feature folder")
        assets[ORIGIN + name] = (MIME[path.suffix], path.read_bytes())
    require(ORIGIN + plan["entry"] in assets, "missing entry asset")
    require(plan["steps"] and plan["viewports"], "expected steps and viewports")
    valid = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
    for label, size in plan["viewports"].items():
        require(valid.fullmatch(label) and len(size) == 2 and
                all(type(n) is int and 240 <= n <= 4096 for n in size), "invalid viewport")
    names = set()
    for step in plan["steps"]:
        require(set(step) - {"name", "text"} in (set(), {"click"}, {"keyboard"}, {"reload"}),
                "expected at most one supported action")
        require(valid.fullmatch(step["name"]) and step["name"] not in names, "invalid step name")
        require(isinstance(step["text"], dict) and step["text"] and
                all(isinstance(s, str) and s.strip() for s in step["text"].values()),
                "expected visible text assertions")
        require(step.get("reload", True) is True, "reload must be true")
        names.add(step["name"])
    return plan, assets


def exercise(page, plan, assets, label, out, baseline):
    from playwright.sync_api import expect
    errors, served, observed = [], set(), []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)

    def serve(route):
        if route.request.url not in assets:
            errors.append("unexpected resource request")
            route.abort()
            return
        served.add(route.request.url)
        mime, data = assets[route.request.url]
        route.fulfill(content_type=mime, body=data,
                      headers={"Content-Security-Policy": "default-src 'self'; img-src 'self' data:; connect-src 'none'; object-src 'none'"})

    page.context.route("**/*", serve)
    page.set_default_timeout(4000)
    page.goto(ORIGIN + plan["entry"])
    receipts = {}
    for step in plan["steps"]:
        name = step["name"]
        before = {selector: page.locator(selector).all_text_contents() for selector in step["text"]}
        if "keyboard" in step:
            button = page.get_by_role("button", name=step["keyboard"], exact=True)
            for _ in range(30):
                page.keyboard.press("Tab")
                if button.evaluate("el => el === document.activeElement"):
                    break
            expect(button).to_be_focused()
            if plan.get("accessibility"):
                require(button.evaluate("""el => {
                  const style = getComputedStyle(el)
                  return style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 2
                }"""), "expected a visible keyboard focus outline")
            page.keyboard.press("Enter")
        elif "click" in step:
            page.get_by_role("button", name=step["click"], exact=True).click()
        elif "reload" in step:
            page.reload()
        for selector, expected in step["text"].items():
            field = page.locator(selector)
            expect(field).to_be_visible()
            expect(field).to_have_text(expected)
        changed = any(page.locator(selector).all_text_contents() != old for selector, old in before.items())
        if changed and ("click" in step or "keyboard" in step):
            observed.append(name)
        for selector, properties in plan.get("visual", {}).items():
            element = page.locator(selector)
            expect(element).to_be_visible()
            for prop, value in properties.items():
                expect(element).to_have_css(prop, value)
        require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {name}")
        require(page.evaluate("""() => [...document.querySelectorAll('button')].every(el => {
          const r = el.getBoundingClientRect()
          return !r.width || (r.left >= 0 && r.right <= innerWidth && el.scrollWidth <= el.clientWidth + 1)
        })"""), f"clipped control at {name}")
        if plan.get("accessibility"):
            require(page.title().strip() and page.locator("html").get_attribute("lang"), "missing title or lang")
            expect(page.get_by_role("main")).to_be_visible()
            expect(page.get_by_role("heading", level=1)).to_be_visible()
            for control in page.get_by_role("button").all():
                expect(control).to_have_accessible_name(re.compile(r"\S"))
                require(control.evaluate("""el => {
                  const rect = el.getBoundingClientRect()
                  return rect.width >= 24 && rect.height >= 24
                }"""), f"undersized button at {name}")
        page.evaluate("document.fonts.ready")
        file = f"{label}-{name}.png"
        png = page.screenshot(path=out / file, full_page=True, animations="disabled")
        require(not errors, f"{name}: browser errors {errors}")
        if baseline:
            require((baseline / file).read_bytes() == png, f"visual change at {file}")
        receipts[file] = hashlib.sha256(png).hexdigest()
    return receipts, {"served": sorted(served), "actions": observed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("features", type=Path)
    parser.add_argument("--baseline", type=Path, help="approved screenshots from an identical environment")
    parser.add_argument("--browser", help="local Chromium executable")
    args = parser.parse_args()
    plan, assets = read_map(args.features)
    from playwright.sync_api import sync_playwright
    root = Path("swarm-runs")
    require(not root.is_symlink(), "linked output directory")
    root.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root, prefix="browser-"))
    print(f"Artifacts: {out}", flush=True)
    with sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=args.browser)
        receipts, journeys = {}, {}
        for label, (width, height) in plan["viewports"].items():
            context = browser.new_context(viewport={"width": width, "height": height},
                                          service_workers="block", reduced_motion="reduce")
            try:
                images, journeys[label] = exercise(context.new_page(), plan, assets, label, out, args.baseline)
                receipts.update(images)
            finally:
                context.close()
        result = {"journeys": journeys, "engine": browser.version, "screenshots": receipts,
                  "accessibility": plan.get("accessibility", False),
                  "baselineCompared": bool(args.baseline),
                  "inputs": {url: hashlib.sha256(data).hexdigest() for url, (_, data) in assets.items()},
                  "featureMap": hashlib.sha256(args.features.read_bytes()).hexdigest()}
        browser.close()
    (out / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(receipts)} browser checkpoints")


if __name__ == "__main__":
    try:
        main()
    except ImportError:
        sys.exit("Install the optional Playwright dependency and Chromium before running browser.py")
