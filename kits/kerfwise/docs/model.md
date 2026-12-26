# Model and search coverage

## One bar

Let raw length be L, end reservations a and b, usable length U = L − a − b,
kerf k and n ≥ 1 positive part lengths with sum P. Form

    gap = U − P − (n − 1) k

A set of parts fits exactly when gap = 0, or gap ≥ k. In the second
case charge one additional closing pass and retain a physical tail of
gap − k. With zero kerf the same rule applies; a positive tail still
requires a separation pass. End preparation is already inside a and b,
so it never shows up again in the separation count.

This depends only on n and P. Any ordering of a fitting set is valid:
a strict prefix must leave room for at least a full separating kerf and
a positive next part. Thus processing globally descending sizes cannot
exclude a feasible arrangement. Absolute marks start at a, and after each
part the next origin advances by its length plus the charged kerf.

The ledger is checked separately, left to right:

    L = finished parts + kerfs + end allowances + saved tail + unsaved tail

Waste includes kerfs, end allowances and unsaved tail. A saved tail is
only the remaining usable center, not a reserved end. No part is spliced.

## Search

No stock is shared by distinct profiles. The objective is additive and
lexicographic, so combining independently optimal profile plans gives a
global optimum. Each group's four initial greedy runs choose open bars
by best or worst remaining fit and vary how unopened stock is selected
(remnants first, longest or shortest).

Depth-first search branches over every feasible already-open bar and every
feasible unopened stock shape with positive count. The following reductions
preserve the optimum:

1. Open bars with equal room are interchangeable. Their purchase costs
   are sunk and any future retained value depends only on final room.
2. Unopened rows with identical kind and length have identical costs and
   capabilities. Their distinct labels are restored as bars are opened.
3. The next part index, remaining row counts and sorted open rooms fix all
   future possibilities and costs. The memo stores at most 12,000 exact
   states per group; a full memo only reduces pruning.
4. Subtract all open room from remaining net demand, ignoring future
   kerfs and trims. Its positive part lower-bounds additional raw length.
   Subtract unused remnant capacity once more to lower-bound additional
   new length. Positive unmet demand requires at least one more bar.
   Trims already committed lower-bound loss. A tuple that cannot beat
   the incumbent can be pruned.

A necessary capacity test includes at least max(0, parts − available bars)
between-part kerfs. The single-part fit test is necessary too: if a part
leaves a strictly positive sub-kerf gap by itself, adding another positive
part and a separating kerf cannot repair that gap.

An interrupted search never proves a result. The global node budget is
spent across demanded profiles in sorted order. A missing layout after a
cutoff is **undecided**, unless another profile independently proves
infeasibility. Inventory and cutting files are written only for complete
jobs. Replay repeats this deterministic decision path, not a wall clock.

## Validation

The independent test oracle assigns each labelled piece to each labelled
physical bar, then checks aggregate gaps directly. Across 350 seeded jobs,
it compares both feasibility and the full four-component optimum with the
planner. The rendering tests parse actual SVG rectangles and compare their
coordinates with exact decimal ratios, including trim, kerf and offcut.
