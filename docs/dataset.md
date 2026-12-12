# Dataset: IBM AML HI-Small

All numbers on this page come from running `python -m src.preprocessing.preprocess` on the raw files. The script writes them to `results/dataset_summary.json`. The exploration notebook (`notebooks/01_dataset_exploration.ipynb`) shows the same data as charts.

## 1. Source and files

IBM's synthetic anti-money-laundering dataset (<https://github.com/IBM/AML-Data>), the **HI-Small** variant ("HI" means a higher share of illicit transactions). We use three files, all kept unchanged in `data/raw/`:

| File | Size | Contents |
|---|---|---|
| `HI-Small_Trans.csv` | 454 MB | 5,078,345 transactions |
| `HI-Small_accounts.csv` | 32 MB | 518,581 accounts with bank and entity information |
| `HI-Small_Patterns.txt` | 0.3 MB | 370 labelled laundering attempts with their pattern type |

## 2. Schema of the transaction file

The raw header is:

```
Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,Amount Paid,Payment Currency,Payment Format,Is Laundering
```

Two columns are both called `Account`. The loader (`src/preprocessing/loader.py`) checks the exact header and then renames the columns:

| Raw column | Project name | Type | Meaning |
|---|---|---|---|
| Timestamp | `timestamp` | datetime (minute resolution) | When the transaction happened |
| From Bank | `from_bank` | string | Sender's bank code. Leading zeros are kept. |
| Account (1st) | `from_account` | string | Sender's account number |
| To Bank | `to_bank` | string | Receiver's bank code |
| Account (2nd) | `to_account` | string | Receiver's account number |
| Amount Received | `amount_received` | float | Amount credited, in the receiving currency |
| Receiving Currency | `currency_received` | category | 15 currencies |
| Amount Paid | `amount_paid` | float | Amount debited, in the payment currency |
| Payment Currency | `currency_paid` | category | 15 currencies |
| Payment Format | `payment_format` | category | Cheque, Credit Card, ACH, Cash, Reinvestment, Wire, Bitcoin |
| Is Laundering | `is_laundering` | int8 | 1 = part of a laundering attempt, 0 = not |

## 3. Data-quality findings

| Check | Result | How it is handled |
|---|---|---|
| Missing values | None in any column | Nothing to do |
| Amounts ≤ 0 | None | Nothing to do |
| Time span | 2022-09-01 00:00 to 2022-09-18 16:18 | Kept |
| Fully identical rows | 9 | **Kept**: two identical transfers in the same minute can be genuine |
| Account number reused across banks | 8 account numbers appear at two banks | Vertex key is (bank, account), not the account number alone |
| Bank codes differing only by leading zeros | 30,528 raw codes become 30,470 if the zeros are stripped, e.g. `0038437` vs `038437` (58 such cases) | Bank codes are kept as strings exactly as written. Zeros are stripped only to join with the reference file. |
| Self-transfers (sender = receiver) | 591,212 (11.6%); 11 of them labelled as laundering | Kept and flagged `is_self_loop` |
| Repeated transfers between the same two accounts | 1,015,736 distinct pairs for 5,078,345 transactions | **All kept** as separate edges |
| Transactions between two different currencies | 72,170 | Used to derive exchange rates (section 4) |
| Same currency on both sides but different amounts | 0 | So `amount_paid` and `amount_received` agree whenever no conversion takes place |
| Accounts missing from `HI-Small_accounts.csv` | 0 of 515,088 | Entity information is available for every account |

## 4. Converting amounts to USD

Amounts are in 15 currencies, so they can't be compared directly. No outside exchange-rate data is used. The rates are worked out from the dataset itself:

1. Each cross-currency transaction gives a ratio: `amount_received / amount_paid` = units of the receiving currency per unit of the paying currency.
2. For each of the 201 currency pairs observed, the **median** ratio is taken. The median is robust to rounding on very small amounts.
3. A **breadth-first search over the currency graph**, starting from US Dollar, multiplies the ratios along the path to give every currency a USD rate (`src/preprocessing/currency.py`). All 15 currencies are reachable.

`amount_usd = amount_paid × rate[currency_paid]`. The original amounts and currencies are kept alongside it.

**How well a single fixed rate per currency explains the data:** for each cross-currency row, the relative difference between the USD value of the amount paid and of the amount received is:

| Median | 99th percentile | Maximum |
|---|---|---|
| 1.9 × 10⁻⁶ | 5.3 × 10⁻² | 0.81 |

All 1,615 rows with more than 1% error involve amounts **below 1 USD**, where the received side is rounded to whole cents (for example, 0.43 RUB received as 0.01 USD). No row of 1 USD or more is off by more than 1%. The derived rates are in `data/processed/exchange_rates.csv`.

| Currency | USD per unit | Currency | USD per unit |
|---|---|---|---|
| US Dollar | 1.0000 | Canadian Dollar | 0.7580 |
| Euro | 1.1718 | Australian Dollar | 0.7078 |
| UK Pound | 1.2917 | Brazil Real | 0.1771 |
| Swiss Franc | 1.0929 | Yuan | 0.1493 |
| Shekel | 0.2961 | Saudi Riyal | 0.2666 |
| Mexican Peso | 0.0473 | Rupee | 0.0136 |
| Ruble | 0.0129 | Yen | 0.0095 |
| Bitcoin | 11,874.40 | | |

## 5. Labels and ground truth

| Measure | Value |
|---|---|
| Laundering-labelled transactions | 5,177 (0.102%) |
| Accounts involved in at least one labelled transaction | 6,357 |
| Labelled transactions by format | ACH 4,483 · Cheque 324 · Credit Card 206 · Cash 108 · Bitcoin 56 · Reinvestment 0 · Wire 0 |

`HI-Small_Patterns.txt` groups labelled transactions into **370 attempts**. Each listed transaction was matched to **exactly one** row of the transaction file (0 unmatched, 0 ambiguous), and every one has `is_laundering = 1`.

| Pattern type | Attempts | Transactions |
|---|---|---|
| CYCLE | 54 | 287 |
| GATHER-SCATTER | 51 | 716 |
| BIPARTITE | 49 | 263 |
| FAN-OUT | 48 | 342 |
| SCATTER-GATHER | 44 | 626 |
| STACK | 43 | 466 |
| RANDOM | 41 | 191 |
| FAN-IN | 40 | 318 |
| **Total** | **370** | **3,209** |

**1,968 labelled transactions (38%) are not in any attempt.** The patterns file is therefore *incomplete* ground truth. Phase 3 evaluates against both sources and keeps their results apart.

## 6. Activity over time

Daily volume is uneven, and almost all normal activity ends after 2022-09-10:

| Period | Transactions | Labelled |
|---|---|---|
| 2022-09-01 to 2022-09-10 | 5,077,237 | 4,522 |
| 2022-09-11 to 2022-09-18 | 1,108 | 655 (59%) |

This comes from how the dataset was generated: laundering attempts that started earlier are still completing. Any analysis that uses time windows must take it into account, because almost every transaction in the last days is labelled.

## 7. Preprocessing steps (in order)

Implemented in `src/preprocessing/preprocess.py`. Logged to `data/processed/preprocessing_log.txt`.

1. Check the header of the transaction and account files. Any difference stops the run.
2. Load with explicit types; parse timestamps with the exact format `%Y/%m/%d %H:%M` (an invalid value raises an error). Add `tx_id` = 0-based raw row number.
3. Derive USD rates (section 4) and add `amount_usd`.
4. Build the account table: every distinct (bank, account) gets an integer `account_id`, in sorted key order, so the ids are the same on every run. Entity information is joined from the reference file.
5. Add `src_id`, `dst_id` and `is_self_loop` to every transaction.
6. Parse the patterns file, match each listed transaction to its `tx_id`, and add `pattern_attempt_id` to every transaction (−1 = none).
7. Write the Parquet outputs, then build the graph once and check that V and E match the tables.

No rows are removed and no raw values are changed.

## 8. Processed outputs (`data/processed/`, not in git)

| File | Rows | Contents |
|---|---|---|
| `transactions.parquet` | 5,078,345 | All raw fields plus `tx_id`, `amount_usd`, `src_id`, `dst_id`, `is_self_loop`, `pattern_attempt_id` |
| `accounts.parquet` | 515,088 | `account_id`, `bank`, `account`, `bank_name`, `entity_id`, `entity_name` |
| `pattern_transactions.parquet` | 3,209 | `attempt_id`, `pattern_type`, `pattern_detail`, transaction fields, `tx_id`, `n_matches` |
| `exchange_rates.csv` | 15 | USD per unit of each currency |

The whole run takes about 76 s on the development laptop.
