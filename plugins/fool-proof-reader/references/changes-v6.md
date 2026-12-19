# v5 to v6 · 변경 사항과 재현 방법

The seven skill names remain available. The revised entry points are [claim-decomposer](../skills/claim-decomposer/SKILL.md) and [rule-verifier](../skills/rule-verifier/SKILL.md). The other five skill files retain their original text.

- [decompose](records.md) adds `--budget`, `--opened`, `--cited`, `--passages`, `--passages-pin` and `@close`. Use `support` and its `missing_for_claim` and `missing_for_requests` fields for the ID check. The separate `passages` result locates quotes by condition. The original `--frozen` option remains available. Without the added flags, the reference examples matched v5. The external study records `gate_cases_key.json` and `passages_key.json` contain the independent expectations for these controls. Run `python -B . test` for the bundled regression tests.
- Use [review](linked-review.md) for linked conditions, an evidence plan, competing provisions, eligible members and the user's requested procedures. A positive amount and an open reconciliation can coexist. Optional [paired loss](loss.md) adds `--pair-loss` for combinations of two unavailable records.
- Use [check-export](inspection.md) for file integrity. It cannot decide whether the underlying claim is true.
- The [register](authority.md) permits explicit purpose, population and approved context rows. Earlier files that omit these fields still use their original metric and scope. The existing arithmetic engine identification `fpr/0.5.0 Python fractions.Fraction` is retained in numerical traces. The package version is 0.6.0.

## Correction to verify-rule · 적용 기준 선별

When an unrelated provision is explicitly inactive for the period, an incomplete descriptive field on that record should not override an otherwise complete, approved provision. The checker screens `draft`, `withdrawn` and `superseded` first. An inactive record carrying the **same complete ID and version** and potentially covering the same metric and scope still requires reconciliation. Confirm historical status independently before interpreting a current register.

Each cell below gives results for separate runs of `verify-rule` with a second entry next to the approved fictional RB rebate. The second has a different ID until the indicated field is replaced with `TBD`. The other input, test and source stay unchanged.

| Status of second entry | Single field set to TBD | Cases | v5 | v6 |
|---|---|---:|---|---|
| draft | metric, scope, version or id | 4 | HOLD · exit 2 | PASS · exit 0 |
| withdrawn | metric, scope, version or id | 4 | HOLD · exit 2 | PASS · exit 0 |
| superseded | metric, scope, version, id or reference | 5 | HOLD · exit 2 | PASS · exit 0 |
| draft or withdrawn | reference | 2 | PASS · exit 0 | PASS · exit 0 |
| approved | metric, scope, version, id or reference | 5 | HOLD · exit 2 | HOLD · exit 2 |

A PASS here covers only the reported amount in the fixture, conditional on the retained approved rule. All 13 changed decisions belong to this one screening correction. The other seven pairs are controls.

## Reproduce the 20 pairs

Keep trusted extracted copies in sibling subfolders `v5` and `v6`. From their parent folder, run the following with Python 3.11+. It builds disposable, fictional registers. A locally computed test digest is appropriate for this controlled example. In a live review obtain the approved digest independently.

```python
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import tempfile

ex = Path("v5/fpr/examples")
register = json.loads((ex / "registry.json").read_text(encoding="utf8"))
rule = next(r for r in register["rules"] if r["id"] == "RB")
with tempfile.TemporaryDirectory() as tmp:
    reg = Path(tmp) / "terms.json"
    for status in ("draft", "withdrawn", "superseded", "approved"):
        for key in ("metric", "scope", "version", "id", "reference"):
            other = dict(rule, id="Different", status=status)
            other[key] = "TBD"
            reg.write_text(json.dumps({"rules": [other, rule]}), encoding="utf8")
            pin = sha256(reg.read_bytes()).hexdigest()
            pair = []
            for version in ("v5", "v6"):
                result = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", version, "verify-rule",
                     ex / "rebate-case.json", "--register", reg, "--pin", pin,
                     "--source", ex / "rebate.csv"],
                    capture_output=True, encoding="utf8")
                assert result.returncode in (0, 2), result.stderr
                pair.append(json.loads(result.stdout)["verdict"])
            print(status, key, *pair)
```

All 119 prior tests were also run with the original test files against the new code. The complete standard output, standard error and exit status agreed for 17 reference commands covering `demo`, `calc`, `fingerprint`, `grade`, `decompose`, `verify-rule`, `match`, `sample-trace` and `trace`. These are the tested examples. The Evidence access and Passage locations exercises cover the new `decompose` options. The `review` and `check-export` commands have separate tests.
