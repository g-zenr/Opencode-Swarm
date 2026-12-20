"""Regenerate the ported pstack principle references from an upstream pstack checkout.

Usage: python tools/port_pstack.py --source PATH/TO/cursor-plugins/pstack --sha COMMIT
Upstream: https://github.com/cursor/plugins/tree/main/pstack (MIT, Copyright (c) 2026 Lauren Tan).
"""
import utils.transport
import utils.session
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".opencode/skills/pstack-principles/references"
# Upstream links and skill names that do not exist in this package, mapped to local equivalents.
REWRITES = {
    "[benchmark-checklist](../benchmark-checklist/SKILL.md) skill":
        "[performance-review](../../performance-review/SKILL.md) skill",
    "For TypeScript syntax, see the **typescript-best-practices** skill.":
        "For language syntax, follow the project's conventions and the **coding-standards** skill.",
}


def split_skill(text):
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not match:
        raise ValueError("missing frontmatter")
    header, body = match.groups()
    name = re.search(r"^name:\s*(\S+)\s*$", header, re.M).group(1)
    description = re.search(r"^description:\s*(.+)$", header, re.M).group(1).strip()
    if description[0] == description[-1] == '"':
        description = description[1:-1].replace('\\"', '"')
    return name, description, body.strip()


def port(source, sha):
    written = []
    for path in sorted(source.glob("skills/principle-*/SKILL.md")):
        name, description, body = split_skill(path.read_text(encoding="utf-8").replace("\r\n", "\n"))
        title, _, rest = body.partition("\n")
        if not title.startswith("# "):
            raise ValueError(f"{name}: body must start with a heading")
        for old, new in REWRITES.items():
            rest = rest.replace(old, new)
        slug = name.removeprefix("principle-")
        text = (f"<!-- Ported from pstack by Lauren Tan (MIT). Source: cursor/plugins@{sha} "
                f"pstack/skills/{name}/SKILL.md. Changes: frontmatter turned into the When line, "
                f"links mapped to this package. -->\n{title}\n\n**When:** {description}\n{rest}\n")
        out = TARGET / f"{slug}.md"
        out.write_text(text, encoding="utf-8", newline="\n")
        written.append(slug)
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, required=True, help="the upstream pstack folder")
    parser.add_argument("--sha", required=True, help="upstream commit the source was taken from")
    args = parser.parse_args()
    if not (args.source / "skills").is_dir() or not re.fullmatch(r"[0-9a-f]{7,40}", args.sha):
        print("Give the pstack folder that contains skills/ and a hex commit SHA.", file=sys.stderr)
        return 2
    TARGET.mkdir(parents=True, exist_ok=True)
    written = port(args.source, args.sha)
    print(f"Wrote {len(written)} principles to {TARGET.relative_to(ROOT).as_posix()}")
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main())
