"""Review project skill and agent instructions without running their examples."""
from pathlib import Path
import re


def inspect_instructions(path, text):
    def finding(rule, line=1, severity="block"):
        return dict(path=path.as_posix(), rule=rule, severity=severity, line=line)

    skill = path.name == "SKILL.md"
    if skill and not re.search(r"^## Evidence\s*\n\S", text, re.M):
        yield finding("missing-evidence")
    if skill and not re.search(r"^name: " + re.escape(path.parent.name) + r"\s*$", text, re.M):
        yield finding("skill-name")
    fenced = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if fenced:
            continue
        for link in re.findall(r"\]\(([^)\s]+)\)", line):
            target = link.split("#", 1)[0]
            if target and "://" not in target and not (path.parent / target).is_file():
                yield finding("broken-reference", number)
        # Review invented identifiers in prose, while allowing CLI flags and file names.
        if path.parent.name != "references" and re.search(r"`[A-Za-z]+\w*[a-z][A-Z]\w*(?:\(\))?`", line):
            yield finding("sample-identifier", number, "review")
    if fenced:
        yield finding("open-code-fence")
