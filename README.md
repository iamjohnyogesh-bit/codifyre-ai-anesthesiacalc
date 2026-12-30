# anesthesiacalc

Anesthesia units and payment per case, with the mistakes flagged before the claim goes out.

Anesthesia is billed in units: a base unit for the procedure, time units for how long the anesthesiologist was there, and a unit for each qualifying circumstance. Get the time units or the base unit wrong and the claim pays short or comes back. `anesthesiacalc` reads a plain CSV of cases, works out the units under the time rule you choose, multiplies by your conversion factor, and tells you which case needs a second look.

Built by [Codifyre AI](https://codifyre.ai).

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-anesthesiacalc.git
cd codifyre-ai-anesthesiacalc
python -m pip install -e .

# a small file of cases with one of every problem in it
python examples/make_example.py

python -m anesthesiacalc examples/cases.csv --conversion-factor 21.50 --as-of 2026-12-30
```

Real output on the generated example file, first few cases:

```
anesthesiacalc 1.0.0  as of 2026-12-30  time rule: ceil
19 cases, 1520 minutes, 215 billed units
payment at $21.50 a unit: $4,622.50
7 errors, 11 warnings, 3 clean cases
verdict: fix the errors first

A17  01402  0 min  base 6 + time 0 = 6 units  $129.00
  error   minutes that will not parse: minutes 'about an hour' is not a number or a clock range
  error   a case with no anesthesia time: a case needs anesthesia time above zero

A7  00630  70 min  base 7 + time 5 = 12 units -> 6 directed  $129.00
  error   modifiers that contradict each other: AA (personally performed) cannot be billed with a medical direction modifier
  warning a medically directed case: medically directed: billed at half the units, 6 instead of 12

A14  00A41  60 min  base 0 + time 4 = 4 units  $86.00
  error   the CPT code does not look like an anesthesia code: CPT '00A41' is not a five digit code

A4  99999  30 min  base 0 + time 2 = 2 units  $43.00
  error   no base units for this CPT: CPT 99999 is not in the base-unit table; pass base_units on the row
```

Exit codes: `0` no errors, `1` findings at or above `--fail-on`, `2` the file could not be read.

## How the units are worked out

```
billed units = base units + time units + qualifying units + extra units
```

- **Base units** come from the tool's table for the CPT, or from the `base_units` column when the row overrides it. The table is a starting point of commonly published Medicare base units; every payer contract differs, so override freely. `python -m anesthesiacalc --list-base-units` prints the whole table to review against your contract.
- **Time units** follow `--time-rule`:
  - `ceil` (default) counts one unit for each 15 minutes started, so 46 minutes is 4 units.
  - `nearest` rounds to the nearest 15 with the usual 8 minute threshold, so 22 minutes is 1 unit and 23 minutes is 2.
  - `exact` keeps the decimal, so 23 minutes is 1.53 units.
- **Qualifying units**: one per qualifying circumstance code on the row.
- **Extra units**: whatever the `extra_units` column says, for the cases your contract treats differently.
- **Medical direction**: when the row carries `QK`, `QY`, `QX` or `AD`, the case is billed at half the units and the tool says so.
- **Payment** is `billed units × conversion factor`. The tool ships no dollar rate: pass `--conversion-factor` or put one on the row, and the payment is your contract's number, not a guess.

## Input format

One row per case.

| column | needed | example | notes |
| --- | --- | --- | --- |
| `case_id` | yes | `A1` | your case or encounter id |
| `cpt` | yes | `00541` | five digit anesthesia code |
| `minutes` | yes | `50` or `09:15-10:05` | a number, a decimal, or a clock range |
| `modifiers` | no | `AA,QK` | commas or semicolons |
| `physical_status` | no | `P2` | P1 to P6, added to the modifiers |
| `qualifying` | no | `99100,99140` | one unit each |
| `extra_units` | no | `2` | added as given |
| `base_units` | no | `15` | overrides the table for this case |
| `conversion_factor` | no | `21.50` | overrides `--conversion-factor` |
| `note` | no | `CABG` | carried through to the output |

## What it checks

| rule | severity | what it catches |
| --- | --- | --- |
| `bad_cpt` | error | missing, or not a five digit code |
| `no_base_units` | error | a CPT with no base units and no override |
| `bad_minutes` | error | minutes that will not parse as a number or a clock range |
| `no_time` | error | zero or negative anesthesia time |
| `short_time` | warning | under five minutes, below most payer minimums |
| `long_time` | warning | over eight hours, usually a doubled time entry |
| `status_missing` | warning | no physical status |
| `status_unknown` | warning | a physical status that is not P1 to P6 |
| `modifier_unknown` | warning | a modifier this tool does not know |
| `modifier_conflict` | error | `AA` or `QZ` billed with a medical direction modifier |
| `qual_bad` | warning | a qualifying circumstance that is not a five digit code |
| `extra_bad` | warning | extra units that are not a number |
| `base_bad` | error | a base-units override that is not a number |
| `cf_bad` | warning | a conversion factor that is not a number, so the file default is used |
| `cf_missing` | warning | no conversion factor, so no payment was worked out |
| `duplicate_case` | warning | the same case id twice |
| `medical_direction` | warning | a medically directed case, billed at half the units |

## Other output

```bash
# machine readable
python -m anesthesiacalc cases.csv --format json > units.json
python -m anesthesiacalc cases.csv --format csv  > units.csv

# a dashboard you can open or attach
python -m anesthesiacalc cases.csv --html dashboard.html --conversion-factor 21.50

# a gate in a script: fail on warnings too, print nothing on success
python -m anesthesiacalc cases.csv --fail-on warning --quiet

# review the base-unit table
python -m anesthesiacalc --list-base-units
```

The dashboard is one self-contained file, light by default with a dark toggle, and no network calls except the font.

## What it does not do

- It does not know your contract. Base units, the time rounding rule, the medical direction split and the conversion factor all vary by payer and by year, so check each one against the agreement you are billing under.
- It does not read the anesthesia record. Time comes from the row, so a wrong time in is a wrong unit out.
- It does not check medical necessity, the procedure code against the diagnosis, or whether the case was urgent or emergent beyond the qualifying circumstance codes you list.
- It is not a coding authority. It is a calculator that shows its arithmetic and flags the rows a human should read.

## Tests

```bash
python -m unittest discover -s tests -t .
```

142 tests, standard library only, no network.

## License

MIT, Copyright (c) 2026 Yogesh Ramasubbu. See [LICENSE](LICENSE).
