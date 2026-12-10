"""Check implemented foundation values against the reviewed design specification."""
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
spec = json.loads((root / "design-system/scanofy/tokens.json").read_text(encoding="utf-8"))
css = (root / "fe/app/design-tokens.css").read_text(encoding="utf-8")
blocks = re.findall(r'(?:^|\n)(:root(?:\[data-theme="dark"\])?)\s*\{([^}]+)\}', css)
assert len(blocks) == 2
for selector, body in blocks:
    mode = "dark" if "dark" in selector else "light"
    actual = dict(re.findall(r"--([\w-]+):\s*([^;]+);", body))
    for name, value in spec["color"][mode].items():
        assert actual.get(name, "").lower() == value.lower(), (mode, name)
    for name, value in spec["radius"].items():
        assert actual["radius-"+name] == f"{value}px", name
    for name, value in spec["shadow"][mode].items():
        assert actual["shadow-"+name] == value, name
print("PASS: light/dark colors, radii and shadows match Design System; no external packages.")
