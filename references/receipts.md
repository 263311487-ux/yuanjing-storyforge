# Reconcile retakes by attempt · 逐次核对返修费用

在[三集返修示例](retakes.md)中点击「试一试 · 把钥匙留给林」，再把 EP02 / S02 勾入预算，点击「导出返修单」。把 `retakes.json` 和下面的示例回执 `receipts.json` 放在同一目录。命令只核对手工记录，不联系服务商、不提交生成任务，也不释放运行器的预留款。

## Try a retry and a pending charge

Export the [retakes demo](retakes.md) with EP01 / S02 and EP02 / S02 selected. Save these fictional attempts as `receipts.json`.

```json
[
  {"episode":"EP01","id":"S02","attempt_id":"a","currency":"CNY","paid":"4.70","charged_seconds":"8"},
  {"episode":"EP01","id":"S02","attempt_id":"b","currency":"CNY","paid":"0.60","charged_seconds":"1"},
  {"episode":"EP02","id":"S02","attempt_id":"c","currency":"CNY","pending":true}
]
```

```sh
storyforge receipts retakes.json receipts.json
storyforge receipts retakes.json receipts.json --out work/reconciliation.json
```

The first command prints JSON. The second creates a new UTF-8 file and prints its path. From a source checkout use `python -m ai_comic_drama.studio receipts` with the same arguments. Invalid input or an existing output path gives exit code 2. A report with pending charges is valid and returns 0.

| 镜头 | 预估 CNY | 已知实付 CNY | 与预估差额 CNY |
| --- | ---: | ---: | ---: |
| EP01 / S02 | 4.70 | 5.30 | +0.60 |
| EP02 / S02 | 3.53 | 待结算 | 暂不比较 |

两镜预估共 8.23 元。第一镜两次扣费合计 5.30 元，超过该镜预留的 5.17 元。第二镜还没有最终金额，不能据此判断两镜一共节省了多少钱。

## Receipt fields

Supply a UTF-8 JSON array with one object per attempt. Use `[]` for no evidence. The separate [single-episode report](studio.md) accepts a shot-to-amount mapping through `--receipts`.

| Field | Rule |
| --- | --- |
| `episode`, `id` | Nonempty strings matching the exported episode and shot IDs exactly. Shot IDs may repeat across episodes. |
| `attempt_id` | Unique, trimmed string across this file. Give each retry its own ID. Repeated equivalent records count once. Conflicting uses of an ID stop the report. Replace a pending record in your input when its final amount arrives. |
| `currency` | Exactly the exported currency on every row, including pending ones. No conversion. |
| `paid` | Required for a settled attempt. Use nonnegative decimal **text** in major units, such as `"0"` for a confirmed free attempt or `"3.528"` for a sub-cent charge. Keep digits on both sides of the decimal point when using one. |
| `pending` | Optional boolean, default `false`. Set to `true` and omit `paid` or use `null` when the charge is unknown. |
| `charged_seconds` | Optional nonnegative duration as plain decimal text or a number. Omit it or use `null` for unknown. Duration alone never determines payment. |

Use only these fields. Never paste a raw invoice or credentials. The command reads the exported `storyforge-revision-1` shot prices in hundredths and checks the selected count and price totals against the summary. Use receipts for the same project and revision. Identifiers alone cannot prove that the invoice belongs to this cut.

## Reading the report

The `storyforge-receipts-1` report uses decimal strings in major currency units. Sub-cent precision is preserved. Unknown amounts and unavailable comparisons are `null`.

- `source` copies the export's SHA-256 fingerprint of the ordered original manifests when present in its expected lowercase hexadecimal format. Otherwise it is `null`. Two different edits of the same originals share this fingerprint. Keep the exported plan alongside your report.
- `totals.estimate` and `totals.reserved` cover **all selected shots**. An unpriced plan keeps both unknown. `totals.known_paid` sums **all supplied settled attempts**, including those outside the budget. The split is `selected_paid`, `unplanned_paid` and `unmatched_paid`.
- `totals.attempts` counts unique attempts. `retries` counts additional attempts for each episode and shot pair. Check `duplicates_ignored`, `pending_attempts` and `missing_shots`. Duration totals require a duration on every supplied attempt in the group.
- `shots` includes every budgeted shot (`selected`), other shots from the plan with receipts (`unplanned`) and unknown episode/shot pairs (`unmatched`). Each row lists its attempts. Status can be `missing` (no receipt), `pending` (all pending), `partial` (some pending) or `finalized` (all supplied receipts settled).
- `comparison` covers **only selected, priced, finalized shots**. It adds all their retry charges and counts each quote once. Positive `paid_minus_estimate` or `paid_minus_reserved` means spending exceeded that amount. In the example `comparison.shots` is 1 and the differences are `"0.60"` and `"0.13"`.

This is an offline check of the records you supply. It cannot discover omitted attempts, verify provider billing, change run state or release budget holds.
