"""Validate proposal tokens, measure contrast and verify source remained unchanged."""
import hashlib
import json
from pathlib import Path

here = Path(__file__).resolve().parent
repo = here.parents[2]
tokens = json.loads((here.parent / "tokens.json").read_text(encoding="utf-8"))


def luminance(color):
    rgb = [int(color[i:i+2], 16)/255 for i in (1,3,5)]
    linear = [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in rgb]
    return sum(c*w for c,w in zip(linear, (.2126,.7152,.0722)))


def ratio(a, b):
    x, y = sorted((luminance(a), luminance(b)))
    return (y+.05)/(x+.05)


checks = []
for theme, colors in tokens["color"].items():
    pairs = [(fg,bg,4.5,"text") for fg in ("foreground","secondary-foreground","muted-foreground")
             for bg in ("background","surface","surface-raised","muted")]
    pairs += [("primary-foreground",bg,4.5,"button text") for bg in ("primary","primary-hover","primary-pressed")]
    pairs += [(fg,fg+"-soft",4.5,"semantic text") for fg in ("info","success","warning","danger")]
    pairs += [("primary",bg,3,"focus") for bg in ("background","surface","surface-raised")]
    pairs += [("border-strong",bg,3,"control border") for bg in ("background","surface","surface-raised")]
    pairs += [("primary",bg,4.5,"link") for bg in ("background","surface")]
    for fg,bg,minimum,usage in pairs:
        value=ratio(colors[fg],colors[bg])
        checks.append(dict(theme=theme,foreground=fg,background=bg,usage=usage,
                           ratio=round(value,3),minimum=minimum,passed=value>=minimum))
baseline=json.loads((here/"source-baseline.json").read_text(encoding="utf-8"))
changes=[name for name,digest in baseline.items() if hashlib.sha256((repo/name).read_bytes()).hexdigest()!=digest]
report={"method":"sRGB relative luminance contrast ratio, no alpha compositing; not a full accessibility audit",
        "checks":checks,"all_passed":all(c["passed"] for c in checks)}
(here/"contrast.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
source={"files_checked":len(baseline),"changed_files":changes,"unchanged":not changes}
(here/"source-verification.json").write_text(json.dumps(source,indent=2),encoding="utf-8")
print(json.dumps({"contrast_checks":len(checks),"failed":[c for c in checks if not c["passed"]],"source":source}))
raise SystemExit(0 if report["all_passed"] and not changes else 1)
