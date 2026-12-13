# Payout Reconcile · 跨境回款对账

**平台说已结算，这笔款在收款流水里找得到吗？** 对照 Amazon 结算表和收款流水，列出需要人工复核的差异。离线运行，不需要 API 密钥，也不上传报表。

| 虚构样例 | 结果 |
| --- | --- |
| A · EUR 95.00 | 可信结算编号、币种、金额及日期窗口一致 |
| B · EUR 123.45 | 金额及日期相符，但没有可信编号，须复核 |
| C · EUR 55.10 | 在声明覆盖的流水中没找到，不代表资金丢失 |

## 30 秒试用 / Quick start

需要 Python 3.10+，无第三方依赖。Windows 可将 `python` 换为 `py`。

```sh
git clone https://github.com/s1166921-png/payout-reconcile.git
cd payout-reconcile
python payout.py examples/amazon.tsv examples/receipts.csv --amazon-v2 --settlement-decimal "," --coverage 2026-11-01 2026-11-30
```

样例故意含差异。退出码 `0` 无待复核项；`1` 有待复核项（仍输出 JSON）；`2` 输入错误。结果包含原始行号。

**回款匹配不等于明细对账。** `matched` 只表示结算汇总与可信收款流水匹配。例如，虚构的 CAD 70.00 汇总与收款一致，明细即使合计 CAD 71.25，也仍会显示 `matched`；工具不核对交易、费用或税额明细。退出码 `0` 也可能包含 `not_positive_payout`（无正数回款），请逐笔看 `status`，不要据此入账。

- 平台输入：Amazon [Flat File V2 TSV](https://developer-docs.amazon/sp-api/docs/report-type-values-settlement) 读取结算汇总行，不合计交易明细。通用 CSV 用 `id,date,currency,amount`，不加 `--amazon-v2`。
- Amazon TSV 中如有带编号的明细却缺少对应汇总行，返回输入错误 `2`，不输出部分对账结果；不以明细或银行记录反推结算金额。整笔结算若在 TSV 中完全不存在，仍需独立的应收文件清单才能发现。
- 收款 CSV：`date,currency,amount,settlement_id`。最后一列可缺省；仅在你已确认对应关系时填入平台结算编号。银行 Trace ID 不是 Amazon settlement ID。用 `--bank-columns 日期 币种 金额 结算编号` 映射其他列名。CSV 使用 UTF-8，日期使用 ISO 格式。
- `--coverage 起日 止日` 仅用于你已确认完整、连续且属于目标收款账户的流水区间（含首尾两日）。`--window` 默认从结算日起向后查 5 个日历日，仅用于筛查，不是到账承诺。只按同币种匹配，金额使用十进制计算。
- 若 Amazon 先付到收款服务商，再提现到银行，应优先核对服务商流水。若手里只有最终银行流水，使用 `--indirect`，工具不会声称验证了第一段回款。不猜汇率，不验证拆分/合并付款，不写账。

**虚构例子：流水有缺口。** 手里的流水只覆盖 11 月 1–10 日和 13–30 日。一笔 11 月 10 日结算的款，默认会查到 11 月 15 日，不能把两份流水写成 `--coverage 2026-11-01 2026-11-30`。先补齐 11–12 日的流水；补齐前不传 `--coverage`，无匹配时会显示 `coverage_unverified`（覆盖未验证），而不是 `not_found_in_statement`（在声明覆盖的流水中未找到）。没有交易的日子也可能有完整覆盖，不要用第一笔和最后一笔交易的日期推断覆盖范围。

## English

Offline reconciliation for Amazon Flat File V2 TSV or generic payout CSV against the receiving account's CSV. An exact trusted ID, currency, amount and review window can establish a match in the supplied statement. An amount/date-only match is a candidate, not confirmation. If a payment provider receives the payout first, a final bank statement alone cannot verify the first leg; use `--indirect`. Use `--coverage` only for a verified, complete, contiguous period for the correct receiving account. If exports have a gap in the search window, omit `--coverage`: an unmatched payout then reports `coverage_unverified`. Transaction dates alone do not establish statement coverage. See the synthetic demo above. Run tests with `python -m unittest -v`.

In Amazon V2 mode, a settlement ID found on a detail row without a matching summary is an input error (exit `2`), not a partial success. A missing settlement that leaves no ID in the file cannot be detected without an independent manifest.

`matched` verifies the settlement summary against the supplied receiving evidence, not the transaction, fee, or tax detail. For example, a fictional CAD 70.00 summary and receipt can match even when the detail sums to CAD 71.25. Exit `0` can also include `not_positive_payout`; inspect each `status`. This is not ledger validation.

Please report issues with fictional data, not customer or bank records. MIT.

Related: [zh-claim-lint](https://github.com/s1166921-png/zh-claim-lint) checks dates and amounts in Chinese drafts against their sources.

Preparing a receiving CSV first? [Statement Normalize](https://github.com/s1166921-png/statement-normalize) converts dates and amounts, separates credits from fees, and keeps a source-row audit.

Already have prepared journal entries? [Voucher Preflight](https://github.com/s1166921-png/voucher-preflight) checks a separate generic voucher CSV for duplicate source lines and debit/credit differences. Neither tool posts entries.
