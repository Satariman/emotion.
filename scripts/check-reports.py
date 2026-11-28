"""Validate collected evidence and surface new blocking signals for review."""
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])


def read(name):
    return json.loads((out / name).read_bytes())


def require(condition, message):
    if not condition:
        raise SystemExit(message)


sast = read("sast.json")
require(not sast["errors"] and not sast["results"] and len(sast["paths"]["scanned"]) >= 5,
        "Review SAST findings, scope or errors")
require(read("secrets.json") == [], "Review secrets in the candidate")
history = read("secrets-history.json")
require(all(hit["RuleID"] == "legacy-demo-credential" for hit in history), "Review new historical secret")
sca = read("sca.json")
require(sca.get("sources") and sca.get("projects") and not sca.get("problems"), "Incomplete NuGet audit")
for project in sca["projects"]:
    for framework in project.get("frameworks", []):
        packages = framework.get("topLevelPackages", []) + framework.get("transitivePackages", [])
        require(not any(p.get("vulnerabilities") for p in packages), "Review NuGet advisories")
image = read("image.json")["Results"]
require({"os-pkgs", "lang-pkgs"} <= {r["Class"] for r in image}, "Incomplete OS or .NET image coverage")
require(not any(v["Severity"] in {"HIGH", "CRITICAL", "UNKNOWN"} for r in image for v in r.get("Vulnerabilities", [])),
        "Review image findings before release")
require(read("sbom.cdx.json")["components"], "Empty SBOM")
for role, count in (("anon", 3), ("user", 6), ("operator", 7)):
    report = read(f"zap-{role}.json")
    require(any(i["key"] == "insight.endpoint.total" and int(i["statistic"]) == count
                and i["site"] == "http://api:8080" for i in report["insights"]), "Incomplete DAST scope")
    require(len(report["site"]) == 1 and not report["site"][0]["alerts"], "Review ZAP alerts")
print("Required reports present. Configured automated checks passed.")
