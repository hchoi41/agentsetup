# Which two records matter together? · 두 자료를 동시에 잃는 경우

Suppose the carrier and the depot both retain a delivery log. Each log supports the same finding. Temporarily withhold one and the finding survives. Withhold the other on a separate trial and it still survives. Withhold both at once and there is no basis for saying that every delivery was early. This can expose reliance on a shared archive, even when neither individual file looks critical.

> 두 자료를 함께 열람할 수 없을 때만 판단이 달라지는 조합을 찾아줘. 원래 판정과 요청 업무 상태는 유지하고, 어떤 원본을 별도로 보존해야 하는지 알려줘.

## Reproduce the example · 따라 해보기

Extract the ZIP and open PowerShell in the folder containing `__main__.py`. The following exercise runs a regular local case. Its supplied digest identifies this specific fictional input. It does not authorize a different review.

```powershell
$example = 'fpr/examples/cases/backup.json'
python -B . review $example --intake
$exampleDigest = 'deeead25c8e7efff6e0cec573e5508f6bba2ed2d6a35c0314a783afb7d5eaace'
python -B . review $example --pin $exampleDigest --pair-loss
```

The [case](../fpr/examples/cases/backup.json) requires a correct rebate and a timely arrival for every eligible delivery. The rule accepts one qualifying log. The two files contain the same observations in different orders. This tests access to copies of information. It does not prove separate collection. The R2 rebate rule and S3 arrival rule both rely on the same terms file.

| Evidence temporarily unavailable | Finding | Reason |
|---|---|---|
| None | PASS | The amount matches and all four deliveries were early |
| Carrier log | PASS | The depot log covers every delivery |
| Depot log | PASS | The carrier log covers every delivery |
| Both logs | HOLD | The rebate still agrees, but no arrival can be established |
| Terms alone | HOLD | Neither governing rule can be applied |

The exercise tests six individual records and fifteen unordered pairs. Only the carrier and depot combination changes the overall finding while each individual loss leaves it unchanged. Protect the terms file separately and check whether both logs share storage or a source system.

Add `--json` to inspect `sensitivity.pairs.rows`. To see all comparisons in Excel, add `--out backup-example --xlsx` using a new directory and the [Excel runtime](inspection.md). Inspect **Sensitivity** for single losses and **Joint loss** for combinations. The original Decision page stays fixed.

## Interpret the limits · 해석 범위

- `--pair-loss` includes the single tests. Every trial starts from the same checked snapshots. Withholding a parent also withholds all declared descendants. Two named losses can remove more than two files. The full set appears in `withheld`.
- A pair is highlighted for the finding only if the combined loss changes it and neither single loss did. Requested work is tracked separately, including each requested test's status and finding. A change after a single loss can matter even when the pair has no special flag. The two singles and the pair are always assessed against the original case.
- Withholding a conflicting record may change the simulated finding to PASS. Keep the original conflict open. Never omit evidence from an actual decision or treat these changes as corrections.
- The exercise does not estimate probabilities, undisclosed common origins or the effect of losing three unrelated sources. It simulates loss of access, not alteration. It preserves all original measurements. Use [step replay](../skills/monte-steps-simulation/SKILL.md) to investigate where an error arises and whether it recurs.
- Pair testing supports up to 24 available records. The total of individual and pair trials times the number of route and rule combinations must be at most 8,192. The working set of available source bytes times the number of trials must be at most 256 MiB. If the limits are exceeded, use `--sensitivity` for individual records alone or remove the optional test. Do not drop a required source to fit the limit.
