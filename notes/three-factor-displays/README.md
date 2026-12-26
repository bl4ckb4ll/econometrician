# Can the shop try the missing display?

The dress stays on screen. The three bits record whether the shop assigns gold shoes, black shoes and a purse to three separate slots beside it. A zero leaves a slot empty. The [ModCloth post](https://isomorphismes.wordpress.com/2013/03/03/regression-on-complexes-iii-modcloth/) suggested the comparison. All counts here are synthetic.

The proposed schedule skips **110**. This is the only display on which the columns ab and abc differ. Suppose the shop also wants to preserve the number of visits for each combination of any two slots, including absences. Can we change the plan so all eight displays occur?

| Code | 000 | 001 | 010 | 011 | 100 | 101 | 110 | 111 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Proposed visits](display.tsv) | 2 | 2 | 2 | 2 | 2 | 2 | 0 | 2 |
| One permitted revision | 3 | 1 | 1 | 3 | 1 | 3 | 1 | 1 |

The shop can reassign four of its fourteen planned visits. If just one visit was planned for 111 instead of two, filling 110 would empty 111. If 110 is **forbidden**, even the original fourteen visits cannot be redistributed at all under these margins.

## Run the example

With [Ithon](https://github.com/dilapidated-shed/ithon/tree/74ab6d6044b07b76a910978437a34a6b5ac6acda) on the path, run these from this directory.

```text
ithon pair_margins.pi < display.tsv
ithon test_pair_margins.pi
```

[The program](pair_margins.pi) accepts the header and all eight rows in tab-separated text, in any row order. Use `yes` or `no` for `permitted` and a nonnegative integer for `visits`. An absent but feasible cell needs `yes` and zero. A forbidden cell needs `no` and zero. Omitted rows carry no such information and are rejected.

The program reports whether ab and abc coincide, all allowed integer steps, and the steps covering all eight displays. If coverage is possible it prints a schedule changing the fewest visits. It plans a future allocation. Never move recorded purchases between displays.

## Why the range is exact

With two bits fixed, the sum over the third bit must stay fixed. Adding k visits to 110 forces a change of −k at each neighbour. Continuing around the cube forces +k on codes with an even number of ones and −k on the odd codes.

If E and O are the smallest planned counts among even and odd codes, requiring at least r visits per display gives **r − E ≤ k ≤ O − r**. Any forbidden code also requires k = 0. The program intersects those conditions for r = 0 and r = 1. Each unit of change reassigns four visits, so the feasible k nearest zero changes the fewest. A visit in each cell gives full column rank for the complete binary interaction model. It says nothing about precision or the validity of a causal interpretation.

[The test](test_pair_margins.pi) groups every schedule of zero through eight visits by its twelve pair totals. It compares the available steps against the other schedules in each group, checks structural zeros, and exercises the report in both directions. This enumeration is independent of the alternating sign calculation.

## What to record

Choosing the bits changes the answer. If c instead records whether there are at least two accessories anywhere on the page, both pairs imply c. No amount of sampling will produce 110. If the question concerns which item appeared first, recording only the final set can discard the comparison even when every cell occurs. Decide separately how to record assignment, rendering order, evidence of attention and the purchase window.

The [worked algebra and two opposite forecasts](https://github.com/walnut-burgundy/Eisenbud-Harris/blob/7161d2cecbb87fecf0d03b029f2e66f3f0f9664e/notes/modcloth.md) explain why choosing a regression term cannot settle the missing comparison. See [the original interaction question](https://github.com/walnut-burgundy/Eisenbud-Harris/issues/1), [the econometric connection](https://github.com/bl4ckb4ll/econometrician/issues/70) and [what a projection discards](https://github.com/bl4ckb4ll/econometrician/issues/71).
