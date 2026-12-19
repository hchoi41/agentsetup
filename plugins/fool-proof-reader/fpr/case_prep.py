"""Display the proposed scope to a reviewer before any supporting files are read."""
from .compute import digest
from .docket import validate
from .io import parse


def intake(raw):
    case = parse(raw.decode("utf-8-sig"))
    _, design = validate(case)
    basis = case["basis"]
    return {
        "stage": "Proposal only. No evidence read, no authorization or finding.",
        "mode": case["mode"], "claim": case["claim"], "scope": case["scope"], "purpose": case["purpose"],
        "period": [case["period_from"], case["as_of"]], "population": case["population"],
        "reviewer": basis["reviewer"], "reference": basis["reference"], "omission_test": basis["omission_test"],
        "checks": case["checks"], "requests": case.get("user", []), "outside": case.get("outside", []),
        "declared_sources": case["sources"],
        "confirm": ["Does the plan cover the entire requested assertion, including obvious ways it could fail?",
                    "Are the original instructions preserved, including any restrictions and required procedures?",
                    "Are the proposed checklist mappings and separate readings faithful to the original intent?",
                    "Do the listed provisions govern this purpose, period and population?",
                    "Do the named records cover that same scope, with accurate transcription and independent origins?"],
        "design_sha256": design, "candidate_sha256": digest(raw),
        "next": ("Have the user or named reviewer compare the proposed scope, rules and sources with the originals. "
                 "Update the record if necessary. Record the final approved digest separately before execution."),
    }


def summary(out):
    body = [out["stage"], out["mode"].title() + " · " + out["claim"],
            out["purpose"] + " · " + out["scope"] + " · " + " to ".join(out["period"]),
            "Population   " + out["population"],
            "Reviewer   " + out["reviewer"] + "   /   " + out["reference"],
            "Omission test   " + out["omission_test"], "", "Proposed tests"]
    for x in out["checks"]:
        body.extend([x["id"] + "   " + x["question"], "    " + x["criterion"], "    Risk   " + x["challenge"]])
        common = [x[k] for k in ("rule", "roster", "report") if k in x]
        body.append("    Sources   " + " + ".join(common + [" or ".join(x["inputs"])]) +
                    "   /   Required inputs " + str(x.get("confirmations", 1)))
    for u in out["requests"]:
        body.append(u["id"] + "   " + u["text"])
        target = u.get("maps_to", "unmapped")
        body.append("    Proposed link   " + target + "   " + u.get("relation", "requested procedure"))
        if "reading" in u:
            body.append("    Separate reading   " + u["reading"])
    if out["outside"]:
        body.extend(["", "Outside scope", *out["outside"]])
    body.extend(["", "Declared records"])
    for key, s in out["declared_sources"].items():
        body.append(key + "   " + s.get("file", "MISSING") + "   /   " + s["origin"] + "   /   " + s["locator"])
    body.extend(["", "Confirm together", *out["confirm"], "", out["next"],
                 "Candidate SHA-256   " + out["candidate_sha256"]])
    return "\n".join("".join(c if c.isprintable() else " " for c in line) for line in body)
