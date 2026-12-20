"""Inventory the visual language already present in a project's UI code. Reads files only."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

SKIP = {".git", "node_modules", "dist", "build", "out", ".next", ".nuxt", ".svelte-kit", "coverage",
        "vendor", ".venv", "venv", "__pycache__", "swarm-runs", ".turbo", ".cache", "storybook-static"}
STYLE = {".css", ".scss", ".sass", ".less", ".styl", ".pcss"}
MARKUP = {".html", ".htm", ".jsx", ".tsx", ".js", ".ts", ".mjs", ".vue", ".svelte", ".astro"}
MAX_BYTES = 512_000
PACKAGES = {
    "react": "React", "vue": "Vue", "svelte": "Svelte", "@angular/core": "Angular", "next": "Next.js",
    "nuxt": "Nuxt", "astro": "Astro", "solid-js": "Solid", "tailwindcss": "Tailwind CSS", "sass": "Sass",
    "styled-components": "styled-components", "@emotion/react": "Emotion", "@mui/material": "MUI",
    "@chakra-ui/react": "Chakra UI", "antd": "Ant Design", "bootstrap": "Bootstrap", "vuetify": "Vuetify",
    "@mantine/core": "Mantine", "@vanilla-extract/css": "vanilla-extract", "@pandacss/dev": "Panda CSS",
    "unocss": "UnoCSS", "class-variance-authority": "class-variance-authority", "framer-motion": "Framer Motion",
    "lucide-react": "Lucide icons", "@heroicons/react": "Heroicons", "@storybook/react": "Storybook",
}
PREFIXES = {"@radix-ui/": "Radix UI", "@headlessui/": "Headless UI", "@fontsource/": "Fontsource"}
TOKEN_FILE = re.compile(r"(^|/)(tailwind\.config\.\w+|components\.json|theme\.(ts|tsx|js|mjs|json)|"
                        r"[^/]*tokens?[^/]*\.(json|css|scss|ts|js)|_?variables\.(css|scss|less)|"
                        r"globals?\.(css|scss)|design-system\.\w+)$", re.I)
COMPONENT_DIR = {"components", "ui", "design-system", "primitives", "atoms", "molecules"}

HEX = re.compile(r"(?<![\w.&/])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
# A JavaScript private member such as "#add() {}" or "#count = 0" also looks like a short hex colour.
PRIVATE_MEMBER = re.compile(r"#\w+\s*(?:\(|=(?!=))")
COLOR_FN = re.compile(r"\b(?:rgba?|hsla?|oklch|oklab|lch|lab)\([^)]*\)")
CSS_DECL = re.compile(r"(?<![\w-])(font-family|font-size|margin(?:-[a-z]+)?|padding(?:-[a-z]+)?|gap|row-gap|"
                      r"column-gap|border-radius|box-shadow|z-index)\s*:\s*([^;{}\n]+)")
JS_DECL = re.compile(r"\b(fontFamily|fontSize|margin\w*|padding\w*|gap|borderRadius|boxShadow|zIndex)"
                     r"\s*:\s*[\"']?([^,\"'}\n]+)")
LENGTH = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em)\b")
MEDIA = re.compile(r"@media[^{]*?\((?:min|max)-width:\s*([\d.]+(?:px|em|rem))")
CUSTOM_PROP = re.compile(r"(?<![\w-])(--[\w-]+)\s*:\s*([^;{}]+)")
VAR_USE = re.compile(r"var\(\s*(--[\w-]+)")
ARBITRARY = re.compile(r"(?<![\w-])[a-z][\w:-]*-\[[^\]\s\"']+\]")
HUES = ("slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|"
        "indigo|violet|purple|fuchsia|pink|rose")
PALETTE = re.compile(r"(?<![\w-])(?:[a-z]+:)*(?:bg|text|border|ring|fill|stroke|from|via|to|outline|divide)-"
                     r"(" + HUES + r")-(?:50|[1-9]00|950)\b")
GRADIENT = re.compile(r"(?:linear|radial|conic)-gradient\(|\bbg-gradient-to-|\bbg-linear-to-")
BLUR = re.compile(r"backdrop-filter|\bbackdrop-blur")
CATEGORY = {"font-family": "font_families", "font-size": "font_sizes", "border-radius": "radii",
            "box-shadow": "shadows", "z-index": "z_index", "fontfamily": "font_families",
            "fontsize": "font_sizes", "borderradius": "radii", "boxshadow": "shadows", "zindex": "z_index"}
TOO_MANY = {"colors": 24, "font_families": 3, "font_sizes": 10, "spacing": 14, "radii": 6, "shadows": 6,
            "breakpoints": 6, "z_index": 8}


def ui_files(root):
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in SKIP for part in rel.parts[:-1]) or not path.is_file():
            continue
        if path.suffix.lower() in STYLE | MARKUP and path.stat().st_size <= MAX_BYTES:
            yield rel


def read_stack(root):
    found = set()
    for manifest in root.rglob("package.json"):
        if any(part in SKIP for part in manifest.relative_to(root).parts):
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        names = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        for name in names:
            label = PACKAGES.get(name) or next((v for k, v in PREFIXES.items() if name.startswith(k)), None)
            if label:
                found.add(label)
    return sorted(found)


def to_rgb(value):
    text = value.lstrip("#")
    if HEX.fullmatch(value) and len(text) in (3, 4):
        text = "".join(ch * 2 for ch in text[:3])
    if HEX.fullmatch(value):
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    numbers = re.findall(r"[\d.]+", value)
    if value.startswith("rgb") and len(numbers) >= 3 and "%" not in value:
        return tuple(round(float(n)) for n in numbers[:3])
    return None


def near_duplicates(colors, limit=20):
    rgb = {value: to_rgb(value) for value in colors}
    rgb = {value: point for value, point in rgb.items() if point}
    pairs, values = [], sorted(rgb)
    for i, first in enumerate(values):
        for second in values[i + 1:]:
            distance = sum((a - b) ** 2 for a, b in zip(rgb[first], rgb[second])) ** 0.5
            if 0 < distance < 12:
                pairs.append([first, second])
    return pairs[:limit]


def scan(root):
    values = defaultdict(Counter)
    where = defaultdict(dict)
    tokens, var_uses, arbitrary, hues = {}, Counter(), Counter(), Counter()
    tells = Counter()
    raw_outside_tokens = 0
    files, token_sources, component_dirs = [], [], Counter()

    def record(category, value, rel, line):
        value = " ".join(value.strip().split())
        if value:
            values[category][value] += 1
            where[category].setdefault(value, f"{rel.as_posix()}:{line}")

    for rel in ui_files(root):
        files.append(rel)
        posix = rel.as_posix()
        is_token = bool(TOKEN_FILE.search(posix))
        if is_token:
            token_sources.append(posix)
        for part in rel.parts[:-1]:
            if part.lower() in COMPONENT_DIR:
                component_dirs[posix.split(part, 1)[0] + part] += 1
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        style = rel.suffix.lower() in STYLE

        def line_of(match):
            return text.count("\n", 0, match.start()) + 1

        for match in list(HEX.finditer(text)) + list(COLOR_FN.finditer(text)):
            line_start = text.rfind("\n", 0, match.start()) + 1
            if not style and match.group(0)[0] == "#" and (
                    PRIVATE_MEMBER.match(text, match.start()) or not text[line_start:match.start()].strip()):
                continue
            record("colors", match.group(0).lower(), rel, line_of(match))
            raw_outside_tokens += not is_token
        declarations = list(CSS_DECL.finditer(text)) + ([] if style else list(JS_DECL.finditer(text)))
        for match in declarations:
            prop, value = match.group(1).lower(), match.group(2)
            if prop.startswith(("margin", "padding", "gap", "row-gap", "column-gap")):
                for length in LENGTH.findall(value):
                    if float(re.sub(r"[a-z]+$", "", length)) != 0:
                        record("spacing", length, rel, line_of(match))
            elif prop in CATEGORY:
                record(CATEGORY[prop], value.strip().rstrip(";"), rel, line_of(match))
        for match in MEDIA.finditer(text):
            record("breakpoints", match.group(1), rel, line_of(match))
        if style or rel.suffix.lower() in {".html", ".htm", ".vue", ".svelte", ".astro"}:
            for match in CUSTOM_PROP.finditer(text):
                tokens.setdefault(match.group(1), " ".join(match.group(2).split()))
        var_uses.update(VAR_USE.findall(text))
        if not style:
            arbitrary.update(ARBITRARY.findall(text))
            hues.update(PALETTE.findall(text))
        tells["gradients"] += len(GRADIENT.findall(text))
        tells["backdrop_blur"] += len(BLUR.findall(text))

    summary = {category: {"distinct": len(counter),
                          "top": [[v, n, where[category][v]] for v, n in counter.most_common(15)]}
               for category, counter in sorted(values.items())}
    drift = []
    for category, limit in TOO_MANY.items():
        distinct = len(values.get(category, ()))
        if distinct > limit:
            drift.append(f"{distinct} distinct {category.replace('_', ' ')} (more than {limit} suggests no fixed scale)")
    pairs = near_duplicates(values.get("colors", {}))
    if pairs:
        drift.append(f"{len(pairs)} near-duplicate colour pairs")
    if tokens and raw_outside_tokens:
        drift.append(f"{raw_outside_tokens} raw colour literals outside token files while {len(tokens)} custom properties exist")
    if arbitrary:
        drift.append(f"{sum(arbitrary.values())} Tailwind arbitrary values ({len(arbitrary)} distinct)")
    unused = sorted(name for name in tokens if name not in var_uses)
    if unused:
        drift.append(f"{len(unused)} custom properties defined but never read with var()")

    total_colors = sum(values.get("colors", Counter()).values())
    if len(files) < 5 and not token_sources:
        case = "greenfield"
    elif token_sources and (not total_colors or raw_outside_tokens / total_colors < 0.3) and len(drift) <= 1:
        case = "established"
    else:
        case = "drifting"
    return {
        "root": str(root), "ui_files": len(files), "stack": read_stack(root),
        "design_md": (root / "DESIGN.md").is_file(), "token_sources": token_sources,
        "component_dirs": [d for d, n in component_dirs.most_common(10) if n >= 2],
        "tokens": {"count": len(tokens), "sample": dict(list(tokens.items())[:40]), "unused": unused[:40]},
        "values": summary, "near_duplicate_colors": pairs,
        "tailwind": {"arbitrary": [list(item) for item in arbitrary.most_common(20)], "palette_hues": dict(hues.most_common())},
        "tells": dict(tells), "drift": drift, "suggested_case": case,
        "limits": "Counts are line-based heuristics. Confirm meaning by reading the token source, "
                  "shared components and representative screens.",
    }


def markdown(report):
    lines = [f"# Design intake: {report['root']}", "",
             f"- Suggested case: **{report['suggested_case']}** (confirm by reading the code)",
             f"- UI files scanned: {report['ui_files']}",
             f"- DESIGN.md present: {'yes' if report['design_md'] else 'no'}",
             f"- Stack: {', '.join(report['stack']) or 'none detected'}",
             f"- Token sources: {', '.join(report['token_sources']) or 'none found'}",
             f"- Component folders: {', '.join(report['component_dirs']) or 'none found'}",
             f"- Custom properties: {report['tokens']['count']}", "", "## Drift signals", ""]
    lines += [f"- {item}" for item in report["drift"]] or ["- none detected"]
    if report["near_duplicate_colors"]:
        lines += ["", "Near-duplicate colours: " + "; ".join(" ~ ".join(p) for p in report["near_duplicate_colors"])]
    lines += ["", "## Values in use", ""]
    for category, data in report["values"].items():
        lines.append(f"### {category.replace('_', ' ')} ({data['distinct']} distinct)")
        lines += [f"- `{value}` x{count} (first at {location})" for value, count, location in data["top"]]
        lines.append("")
    if report["tokens"]["sample"]:
        lines += ["## Defined custom properties (first 40)", ""]
        lines += [f"- `{name}`: `{value}`" for name, value in report["tokens"]["sample"].items()]
        lines.append("")
    tailwind = report["tailwind"]
    if tailwind["palette_hues"] or tailwind["arbitrary"]:
        lines += ["## Tailwind", "", "Palette hues used: " + ", ".join(
            f"{hue} x{count}" for hue, count in tailwind["palette_hues"].items())]
        lines += [f"- arbitrary `{value}` x{count}" for value, count in tailwind["arbitrary"]]
        lines.append("")
    lines += ["## Generated-look signals", "",
              f"- gradients: {report['tells'].get('gradients', 0)}",
              f"- backdrop blur: {report['tells'].get('backdrop_blur', 0)}", "", f"_{report['limits']}_"]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--markdown", action="store_true", help="print a readable report instead of JSON")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"Not a directory: {root}", file=sys.stderr)
        return 2
    report = scan(root)
    sys.stdout.write(markdown(report) if args.markdown else json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
