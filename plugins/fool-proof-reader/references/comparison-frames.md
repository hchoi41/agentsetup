# 홍익 and 영희 · What does the frame make us compare?

The only age information supplied is that **both are over 30**. Their exact ages and sex are unspecified. Keep those facts fixed while changing the comparison.

## 1. Are they on the same side of 30?

Choose a threshold because the question is about membership. The boundary belongs to the first group.

| Age ≤ 30 · 30세 이하 | Age > 30 · 30세 초과 |
|---|---|
| Neither person | 홍익, 영희 |

**Supported** — They share an age band.  
**Still open** — Whether they are the same age, which person is older and the size of the gap.

Try two hypothetical pairs, 31 and 32, then 32 and 31. Both pairs produce the same age-band result, but the older person changes. That is enough to show why this frame cannot answer “Who is older?”

## 2. Would they share a cell if we added sex?

A second axis forces a new question. Is that property relevant to the comparison, and do we know enough to place each person? The source gives no sex values. Keep both people in the over-30 group with their column unassigned.

The two illustrations below assume a hypothetical two-category coding for the second axis. A and B are placeholders. Neither illustration asserts a fact about either person. A dash means no person in that cell **under the stated scenario**.

### If the two records have the same category

| Age band | Category A | Category B |
|---|---|---|
| ≤ 30 | — | — |
| > 30 | 홍익, 영희 | — |

### If their categories differ

| Age band | Category A | Category B |
|---|---|---|
| ≤ 30 | — | — |
| > 30 | 홍익 | 영희 |

Both illustrations fit the age evidence. The first comparison holds in both. The joint classification depends on the new information. Do not assign a category from a name or squeeze out-of-scope values into either column.

## 3. What if we need to compare more properties?

For a side-by-side comparison, give each property a row. This makes each missing observation visible and leaves room for another relevant property.

| Property | 홍익 | 영희 | What we can conclude |
|---|---|---|---|
| Age band | > 30 | > 30 | Same band under this rule |
| Exact age | Unknown | Unknown | No age ranking or gap established |
| Sex | Unspecified | Unspecified | Same or different remains open |

If the question instead concerns how the original two-way comparison changes across a third condition, repeat the matrix for each condition while keeping the axes fixed. If the question is still only whether both are over 30, the first split is sufficient.

To turn the three properties into an editable Excel comparison, run `python -B . ab-compare '@age' age.xlsx`. [AB-compare-tester](../skills/ab-compare-tester/SKILL.md) extends the table to larger sets of properties with up to five category levels.

## 4. Apply the same reasoning to a report

“Does the amount reconcile?” calls for a total. “Was every item included exactly once?” calls for an alignment by key. In the [order example](../README.md), the same four reported rows total USD 120 and still omit D while counting B twice. Lining them up changes which claim we can check.

**Use this prompt when selecting a rule.** What would I be unable to see if I used this frame, and could it change my answer?
