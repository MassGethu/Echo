# Ghost field verification

A visit scores higher when it can clarify a wider possible decline for a
higher-weight species, with a small extra share for regional uncertainty.
For each site, add conservation weight × probability of decline × half
the width of the change interval across species. Add the late-wave mean
width of the regional ALL-species occupancy interval for the same site
set, divided among that region's sites in the set. Missing terms contribute
no score. The JSON breakdown records the terms that were available.

The stage reads the Ghost site, species, trend and regional trend tables.
It writes ranked `ghost_priority.parquet` and `field_plan.json`. BLIND
sites are the default candidates because CAL sites already have reference
truth. Regional priority totals, counts of genuine and apparent loss
labels and mean change interval width describe the selected sites.
Candidate priority totals describe all eligible sites. Each visit's
reason summarizes its cost, leading species contributions and loss counts.

The optimizer finds the highest total priority within the budget and
regional minimum. For each region it keeps the best partial set for each
cost and count, then combines the regional solutions. Each site is
considered once. Equal scores favor lower cost, then site IDs. The
comparison rules visit in order of priority per cost, priority alone,
or cheapest first. Each rule reserves enough budget to finish meeting
the regional minimum. The random comparison averages 1,000 feasible
plans built in seeded random site order. This samples visit order and
does not sample all feasible subsets uniformly.

Run `python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages plan`
after clean and occupancy. Config uses `plan.budget` (30),
`plan.min_per_region` (2), `plan.candidates` (BLIND, CAL, ALL or a site ID
list), `late_waves` and `seed`. The timestamp is the Git commit date so
reruns at the same revision produce identical files. Inputs are synthetic.
BLIND predictions corrected for survey effort and detector changes remain
unverified.
