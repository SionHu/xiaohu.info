# Four grasp strategies

Use [Grasps](https://xiaohu.info/projects/rgb-to-humanoid/?scene=retail&mode=editor&method=huro) to choose a product, strategy, target and hand. The comparison grid reports passes and reviewed trials out of nine. All results compares the native sweeps. Run all three hands reruns one selected strategy in the browser. Repeat on the same edited target for the other strategies. A dash means untested. View the closure frame at nominal friction and zero offset to inspect the posture, then inspect individual outcomes in the nine-condition grid.

## What changes

1. **Fixed** uses the existing open and close commands and the same annotated target.
2. **Contact IK** uses bounded nonlinear least squares to adjust the wrist center and finger closure before the trial. The objective places opposing distal patches near the nominal package surfaces, allowing a small preload through force-limited servos. The target half-depth comes from the nominal shape, with approximate local sections for flexible surfaces. A contact target is not a constraint on motion. No measured object offset or rollout feedback enters the fit.
3. **HuRo + IK** adds a regularizer on finger closure from the upstream [HuRo Stage 8 trajectory solver](https://github.com/3587jjh/HuRo/blob/082fb40e4e2e4304ccf82d53fdaf36747bc32d75/pipeline/retargeting/retargeter.py). We convert each benchmark hand into a wrist-rooted URDF and check its forward kinematics against MuJoCo. The retargeter fits the wrist and corresponding fingertip landmarks for two selected RGB frames per clip. It uses the thumb and index for Dex1, adds the middle finger for Dex3 and uses all five fingers for BrainCo. The two joint solutions are averaged to give a posture prior. A fixed wrist frame removes camera translation and alignment costs. Time smoothing is isolated within each pair. This benchmark does not estimate a world-frame trajectory or imitate full-body motion.

The five excerpts use local CPU MediaPipe world landmarks. They are wrist-relative estimates. HuRo stages 1–7 and the robot overlay are not run. Two frames cannot capture the full manipulation. P123 mirrors one observed hand across the pouch and uses Pure Harmony footage as a proxy. P062 uses Chips Oman shelf fronting as a proxy for a Lay’s bag transfer. P118 flavor and P046 pasta cut are unverified. See [clip hashes and excerpt-relative times](../strategies/excerpts.json).

4. **Path search** tests six candidates per hand and target. It uses the contact IK seed and nominal geometry without a human pose prior. [Inspect the comparison](https://xiaohu.info/projects/rgb-to-humanoid/?scene=retail&mode=editor&method=directional&summary=1) or [download the planning probes](../strategies/probes.csv).

## Directional search

Each of the three hands has 15 targets, with three possible arrival directions and two finger fits at each. This gives each hand exactly 90 paired planning trials and 135 paired evaluation trials. Equal budget means the same number of dynamics evaluations, independent of finger count. Solve time can differ.

- A top entry competes with two paths tilted 30° to either side. Side sites use the original lateral approach and two inclined front/back alternatives. P123 mirrors the two wrists and tests paired converging approaches from the front and back.
- The initial wrist translation changes. Entry distance, closure time, final wrist orientation, transfer and release remain fixed for each fit. The platform is a translating wrist test rig. It does not evaluate bottom scoops, a rotating wrist, whole-arm reach, shelf clutter or independent bimanual control.
- Every direction tests the direct contact fit and a blend of 90% neutral closure and 10% contact closure with a quarter of the wrist correction. The blend also searches individual opening commands on the full approach. Both fits keep the same actuator bounds.
- MuJoCo tests every candidate at μ 0.48 and zero offset in both timesteps. Ranking rewards accepted task completion, upward support relative to weight, sustained contacts and hold duration. It penalizes penetration along the path, blocked approaches and review outcomes. Ties favor earlier candidates, starting with the original path. A planning win can still be a miss.
- Each winner is frozen and hashed before scoring at the nine combinations of μ 0.15, 0.35, 0.65 and offsets −10, 0, +10 mm. Forces come from simulation contact. No object attachment or trajectory correction is used. The three older grids retain their original trials. Their geometry was revalidated and exported browser models were byte-identical after adding the entry command.
- The browser uses the published winner at exact reference coordinates. Edited coordinates trigger six fresh paired probes per hand in WebAssembly. For interactive speed the browser uses the original opening and ranks task outcome, hold duration, lift, blockage and review flags. It does not reproduce the native support-force and preshape optimization. Edited results stay on the device.
- The dashboard displays the base approach, the three direction arrows and the six planning outcomes separately from the nine scored conditions. Use the hand selector to see each winner. The selected path is highlighted in teal.

To rerun only this method from the generator directory in the benchmark environment, run `python directional.py` followed by `python verify_strategies.py --record`. A single SKU can be regenerated with `python directional.py p062`. This comparison is a controller benchmark and cannot isolate hardware capability. In particular the HuRo baseline has a four-candidate budget.

## Reference grasp screening

The P118 controller uses a different yaw convention from the nominal IK rig. Dex3 and BrainCo map a local wrist correction (x, y, z) to (y, −x, z) before converting to the controller frame. Dex1 retains its original orientation. The browser regression test covers each hand and product.

For the P010 and P046 comparison, Dex3 now begins with its distal thumb at the upper bound of 0 radians. The archived package experiments used +0.04 radians. All three comparison methods use in-range starting positions. The model verifier checks all exported initial actuator positions.

HuRo + IK now includes an offline controller search. The measured difference against contact IK includes the search budget and cannot isolate the contribution of video.

1. Keep the original HuRo solve as a candidate. Generate alternatives by blending closure with the neutral command, reducing wrist shift, or raising clearance with additional preload. For each alternative, perform a bounded coordinate search over individual actuators toward the first HuRo posture. Mimic joints stay coupled.
2. Sample the entire collision model at 13 points on the straight approach. Reject initial overlap, penalize squared penetration along the path and keep the original abort logic during physics simulation. Sampling can miss collisions between points.
3. Run candidates at zero offset with planning friction 0.48 using both benchmark timesteps. During horizontal transfer sample every 10 ms. Sum world vertical hand forces on the product, divide by weight, clip each signed ratio to [−1, 1] and average. Count the share of samples with at least two loaded links. This measure includes shear and does not prove opposition.
4. Rank by paired task success, weight support, contact duration, sustained hold and agreement with the second HuRo posture. Penalize blocked approaches, review cases and path penetration. Freeze one command set per hand and site before evaluating the nine test conditions. Infeasible candidates can still rank first when none succeed. The fixed and contact-only baselines do not use this search.

The browser reuses these plans on exact reference targets. Edited targets receive online IK without offline screening. The per-target planning diagnostics are separate from scored trials. All strategies still release on schedule and have no object pose override. The existing HuRo inputs supply a posture prior. Human contact forces and continuous fingertip tracks are unavailable.

## Workflow review

- [dex-retargeting](https://github.com/dexsuite/dex-retargeting) maps joints by name. Add a URDF-to-MuJoCo round-trip test with asymmetric finger poses, wrist axes and mirrored hands before accepting a new embodiment.
- [DexGraspNet](https://github.com/PKU-EPIC/DexGraspNet) separates generation from validation. Its [energy function](https://github.com/PKU-EPIC/DexGraspNet/blob/main/grasp_generation/utils/energy.py) combines distance, force closure and penetration costs. Its [Isaac validator](https://github.com/PKU-EPIC/DexGraspNet/blob/main/grasp_generation/utils/isaac_validator.py) tests rotated grasps with default hand and object friction of 3.0. Borrow the rotation stress test, keeping our own friction grid. Keep a frozen candidate set and test unseen mass, offsets, orientation and packaging batches after measuring them physically. The present grid is a development benchmark.
- [GraspGen](https://github.com/NVlabs/GraspGen) demonstrates collision filtering against a scene point cloud. Add shelf and neighboring inventory to these wrist-only tests before claiming stocking feasibility. Its stock grippers differ from these hands.
- [DexMachina](https://github.com/MandiZhao/dexmachina) targets functional bimanual retargeting. Collect both hands for P123 and evaluate asymmetric load sharing and controlled release. A mirrored wrist cannot test these behaviors.
- Add an equal-budget search without HuRo, retain a separate frame-only control, and measure real hand pad friction, coupling and force limits on a small SKU subset. Report physical uncertainty independently from controller failure.

## Comparable conditions

All native strategies use the same annotations, approach orientations, wrist trajectory timing, physical objects, contact models, masses, friction settings, actuator limits, finger rate clamps, release and scoring code. P062 uses the original compliant pads. Pad mounts are built before fitting any closure. Commands compensate for the existing controller gains at the input. No constraint or external force attaches the product. Over-speed, flex inversion, insufficient bilateral contact on an otherwise passing P123 trial or timestep disagreement force review. Holds are measured during transfer using the original thresholds. Wrist rigs lack arm reach and shelving. Repeated configurations on five estimated packages are not independent hardware validation.

Published results come from the native solver. [Download all paired outcomes](../strategies/comparison.csv). The browser uses the same reference commands for the 15 reference targets. Edited targets use a damped least-squares fit with the same contact patches and HuRo priors. The native fit uses SciPy. Browser and native contacts can diverge, so their reports stay separate. A custom browser rerun uses the SKU’s existing demonstration, not newly inferred video.

## Reproduce

Run from the generator directory in a checkout of the website. Install the existing physics requirements separately from the HuRo environment. The original videos are not redistributed. Point an input manifest at the local excerpts in the same order as the provided example. The published landmark arrays also allow replaying the solve without source videos.

```sh
python3.12 -m venv /tmp/huro-hand
H=/tmp/huro-hand/bin/python
"$H" -m pip install -r requirements-huro.txt
git clone https://github.com/3587jjh/HuRo /tmp/HuRo
git -C /tmp/HuRo checkout 082fb40e4e2e4304ccf82d53fdaf36747bc32d75
"$H" extract_landmarks.py /path/to/excerpts.json /tmp/points.json
PYTHONPATH=/tmp/HuRo "$H" human_hand.py /tmp/points.json ../strategies/priors.json
python primitives.py
python primitive_preview.py
python export_web.py
python contact_plans.py
python browser_contacts.py
python verify_primitives.py --record
python verify_web_models.py --record
python support_planner.py
python strategy_sweep.py
python directional.py
python verify_strategies.py --record
```

For existing HuRo stage 4 or later Parquet data, install pyarrow in the HuRo environment. Replace each excerpt path and SHA-256 with the Parquet file path and its digest and add `"rows": [i, j]` and `"side": 1` for the right hand or 0 for the left. The reader requires the HuRo hands struct with valid kpts3d. Preserve the same number of selected frames per SKU. Review the visual match and update source metadata before changing any public references. The published grid and validator expect two frames.

Use the existing release instructions for baseline checks, web model hashes and deployment. The release gate validates stored trials, source hashes and plans. It does not run the entire dataset in CI.
