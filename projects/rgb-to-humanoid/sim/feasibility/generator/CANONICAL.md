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

## Refit pilot

The Grasp refit dialog is a separate experiment for the four products that had zero-pass hands. The can is unchanged. Each hand uses its frozen approach fit as the starting point. Candidate generation adjusts the wrist center in the product frame and the closure setpoints. The benchmark retains the existing joint clipping, actuation, contact, start and paired scoring checks. Refit scores apply only at the selected direction and twist. Never substitute a selected nine-condition score for the full grid.

Run these commands from the generator directory in the same Python environment.

```sh
python refit.py p062
python refit.py p123
python robust_refit.py p046
python robust_refit.py p010
python -c "from unload import release_study; release_study('p046')"
python -c "from unload import release_study; release_study('p010')"
python verify_refit.py --record
python verify_refit.py
```

The deformable models use 40 proposals per hand at friction 0.60 and +3 mm offset. P010 and P046 use 200 proposals per hand at 0.645 and −2 mm. Their eight finalists are ranked by accepted placements across screening and four additional probes at 0.34 and 0.64 with ±7 mm offsets, breaking ties by the continuous score. Budgets count attempts, including duplicate proposals and obstructed starts. P046 concentrates both proposal branches on the top pose. Direction choices were informed by prior results. Evaluation uses the original nine conditions, so this is exploratory and does not establish generalization.

The release study uses the unchanged top fit at zero twist. It adds a smooth vertical command at 200 Hz during descent and withdrawal, reaching +1 or +3 mm during opening, before enforcing the existing 3 mm servo error cap. It never modifies measured state or object forces. The zero variant reproduces the original nine conditions exactly. The release study is independent of the finger refit. The CSV includes both studies and reports raw outcomes at both timesteps. Review decisions override apparent successes.

## P123 and P062 material validation

Directions defaults to the strain-hardening results for these two SKUs. Original material reopens the frozen release. These are offline native MuJoCo rollouts. The live annotation editor and older benchmarks still use their own original models. The mesh, hand poses, friction assignments, object masses, actuator and speed limits, contact parameters, gravity, controller and success tests stay fixed in the matched comparison.

For each tetrahedron, compute the deformation gradient F from current and rest edges. With Green strain E = (FᵀF − I)/2 and Poisson ratio 0.30, use the dimensionless elastic energy e = E:E + 0.75 tr(E)². Each step scales the original element stiffness tensor by 1 + min(200, (e / 0.035)²). The scale is evaluated from the preceding state and held constant over a step. Baseline P062 end reinforcement remains. This is a numerical model of local hardening, not a calibrated constitutive law for granular fill, trapped gas, plastic film or seams. The strain scale was selected after stress testing previously inverted cases. It does not guarantee non-inversion outside the tested envelope.

The native kernel reads vertex positions and updates stiffness only. It never clips vertex motion or applies support forces. Every physics tick measures signed volume ratio J = det(F) against the rest geometry. The gate also keeps the original 5 ms samples and rounded snapshot test. Nonpositive ratios reject the release. Geometry, mesh and scorer provenance inherit the audited frozen inputs. A separate gravity-loaded platen test measures compression and recovery with no grasp controller. The CI check compiles the kernel, tests rigid transformations, reflections and perturbations against NumPy, and repeats both platen tests at both timesteps. These checks are numerical. Physical validation still requires measured package force curves and instrumented real grasps.

Run from the generator directory in the pinned environment. Use a fresh STRAIN_CACHE directory for an independent rerun.

```sh
cc -O3 -shared -fPIC strain.c -o libstrain.so -lm
python flex_sweep.py
python flex_bench.py
python flex_refit.py
python flex_select.py p123
python flex_select.py p062
python verify_strain.py --record
python verify_strain.py
```

The paired CSV labels the complete canonical grid, all original calibration probes and original finalists. Reselected rows are separate new evaluations. They use the original continuous ranking on the updated calibration results, excluding review, obstructed and overlap outcomes. No evaluation scores enter selection. New selection compares each selected plan to the directional fit at the same approach and twist. Each hand can select a different approach. Do not pool those nine-condition results with the canonical grid.

## P123 grasp-only pilot

P123 defaults to grasp only. Full transfer is retained separately. All other SKUs still report full transfer. Evaluation ends at 2.1 s before lowering. Both original timesteps require clearance above 20 mm, loaded contact with both hands (>0.01 N normal contact per link) for at least 145 of 160 samples at 5 ms spacing, and loaded bilateral clearance at the last sample. The original 2 mm penetration threshold, speed limits and positive signed volumes apply up to this cutoff. Joint speed and element orientation are tracked at the physics step rate. Contact metrics use the original 200 Hz sampling.

The archived two-link hold count is a necessary condition. A shorter hold at either timestep cannot qualify, so it is labeled short without an additional simulation. Only duration-eligible cases are replayed for phase-specific measurements. The replay must reproduce both archived hold counts. A blank audit field means the trial failed an earlier gate or was obstructed. The pilot evaluates previously selected grasps without selecting on the new metric. The hand pose preview remains the closure frame.

```sh
python grasp_phase.py p123 old
python grasp_phase.py p123 new
python verify_hold.py --record
python verify_hold.py
```

## Fast development loop

Run one local A/B experiment before a larger sweep. For this first hypothesis, reducing closure excursion by 10% might reduce speed and penetration failures without losing holds. Use the compiled kernel from the material protocol and a result directory outside the website repository.

```sh
python pilot.py --gain 0.9 --out /tmp/p123-dev
python pilot_report.py /tmp/p123-dev/*/results.json /tmp/p123-report.html
```

Each experiment saves its protocol before stepping. The fixed pilot uses all three selected fits and three shared development conditions (μ, Y in mm) of (0.35, 0), (0.65, −10) and (0.65, 0). Each pair uses the same approach and object configuration. Both integration rates must pass. Every baseline decision is checked against the archived P123 grasp-only decision. Cache keys include simulator version, raw inputs, implementation and compiled material hashes. Report generation takes one result file. With multiple experiments, specify the desired protocol directory.

An obstruction or inversion invalidates the comparison. Require at least one new hold, no lost holds, and no increase in the combined number of speed and penetration failures. Only a promising result warrants repeating the command with --grid. It remains a single-SKU experiment. Never promote on the basis of the selection grid alone. Reserve unseen offsets, package fills and friction values for validation, with independently measured material and contact ranges before interpreting results as hardware limits. Keep a run directory per protocol. Nothing in this loop publishes results or rewrites an existing benchmark.
