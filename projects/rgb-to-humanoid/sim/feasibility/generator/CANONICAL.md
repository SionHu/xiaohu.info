# Directional feasibility

From the retail dashboard choose Directions. Choose the product and hand, rotate the product, select a direction, then compare the five twists. The three comparison cards share the same target, approach, and twist. The hand preview uses the center condition only. It shows a sampled frame during closure at the 1 ms timestep, or the rejected starting pose. The arrow describes the starting side, not a measured force.

## Reproduce

Use Python 3.12, the generator requirements and networkx. Start in this directory with the approved meshes, web rigs and frozen strategies in place.

```sh
python verify_strategies.py
python verify_canonical.py --preflight
python canonical.py
python verify_canonical.py --record
python verify_canonical.py
node verify_directions.mjs http://127.0.0.1:8972
```

The browser test expects the repository root served at the given URL. For a fresh run leave CANON_CACHE unset. For interruption recovery, set it to a dedicated directory for that revision only. To regenerate one SKU, supply its inventory ID to canonical.py. Use --record only after auditing the changes. The release checks verify the grid, input fingerprints, paired scores, start classifications, CSV and browser display. They do not rerun every dynamic trial.

## Protocol

One frozen site per SKU and one previously fitted finger plan per hand and site. The site index in sites.json is 0 for P123 and 1 for the other four. The starting translation follows a unit vector from the target toward the hand. Entry lengths are 70 mm for P118, 110 mm for P123 and P062, and 155 mm for P010 and P046. Front is −Y. Align +Z with the entry vector by shortest rotation, using X for the antipode. Apply the chosen right-handed twist about that vector. Keep the resulting wrist orientation fixed. Mirror the second P123 hand across X.

The grid crosses 10 directions, 5 twists, 3 hands, 5 products, 3 friction settings and 3 lateral offsets. Reject a start before stepping if a hand geometry center lies below the support plane or penetration exceeds 0.1 mm. The recorded reason is the first detected obstruction. Clear starts run both original timesteps. Review flags take priority over apparent task success. The paired results reuse the original contact controllers, material models, actuator limits, gravity, transfer path and scoring. There is no grasp attachment.

The CSV has one row per condition, with paired dynamic measurements blank for obstructed starts. Accepted / tested excludes obstructed starts and includes reviews in the denominator. Clear starts / 9 shows access. No review / tested includes consistent task failures. Do not interpret these as independent random samples, real-world success probabilities or full-arm reachability. Test other targets and finger configurations before attributing a failure to hardware.
