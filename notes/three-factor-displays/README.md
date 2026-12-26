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

## What if the shop tried 110 but kept only summaries?

[Check the pooled report](check_pooled.pi) with `ithon check_pooled.pi` in this directory. The earlier schedule problem had no sales data. Here the seven old rates in code order are 10, 10, 10, 10, 9, 9, unknown, 11 purchases per 100. A new randomized batch retains only the overall rate (10) and three identical pair tables. In each table the shares for 00, 01, 10, 11 are 45%, 15%, 15%, 25%. Assume the display means carry over. All inputs are invented population quantities.

The checker gives total mass 4,000 to the new assignment law so the example can run in integers. It chooses the 111 count, reconstructs the doubles from pair totals, singles from slot totals and 000 by subtraction. It verifies all twelve margins. Of 601 nonnegative tables on this grid, 564 admit a purchase rate between 0 and 100 for 110. These counts say nothing about how likely any table is.

For each table subtract the seven known contributions from 40,000, then subtract 10 times the mass of 110. Dividing the remainder by the mass of 110 gives the change in purchases per 100 relative to 010. Zero mass would leave the new total unexplained.

| Assignment | Mass of 110 | Remainder | Mass with at least two slots filled | Change |
| --- | ---: | ---: | ---: | ---: |
| Lower endpoint | 150 | −250 | 1300 | −5/3 |
| Upper endpoint | 375 | −25 | 1750 | −1/15 |
| Pool equal traffic at 10% and 70% | 312 | −88 | 1624 | −11/39 |
| Symmetric allocation | 520 | 120 | 2040 | +3/13 |

The first three rows use a shared fill probability per visit, with fresh independent draws for the three slots. For the first row mix 1/4 and 1 with weights 4/5 and 1/5. For the second mix 0 and 5/8 with weights 9/25 and 16/25. The checker counts the ways each display arises under each generator, separately from reconstructing the tables. It also checks the two [moment conditions](https://arxiv.org/pdf/1603.08442#page=4) on the grid. Permutation symmetry alone allows the last row.

**One additional count** resolves the sign for these exact inputs. Count visits with at least two slots filled. Above 1,800 per 4,000 add gold, below 1,800 leave the slot blank, and at 1,800 the means tie. Only the three assigned slots enter this count. With sampling error or a change in who sees which layout, the same inference needs further work.

An optional argument names the Macaulay2 stdout file. In this mode the checker also requires all four rows in the order above, with fields label, mass, remainder and extra count. Empty, truncated and numerically wrong reports fail. See [the continuing question](https://github.com/walnut-burgundy/Eisenbud-Harris/tree/notes/modcloth-design-ideals/notes) for the algebra.
