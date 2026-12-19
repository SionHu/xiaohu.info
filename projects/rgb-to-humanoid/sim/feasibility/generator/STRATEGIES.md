# Three grasp strategies

Use [Grasps](https://xiaohu.info/projects/rgb-to-humanoid/?scene=retail&mode=editor&method=huro) to choose a product, strategy, target and hand. The comparison grid reports passes and reviewed trials out of nine. All results compares the native sweeps. Run all three hands reruns one selected strategy in the browser. Repeat on the same edited target for the other strategies. A dash means untested. View the closure frame at nominal friction and zero offset to inspect the posture, then inspect individual outcomes in the nine-condition grid.

## What changes

1. **Fixed** uses the existing open and close commands and the same annotated target.
2. **Contact IK** uses bounded nonlinear least squares to adjust the wrist center and finger closure before the trial. The objective places opposing distal patches near the nominal package surfaces, allowing a small preload through force-limited servos. The target half-depth comes from the nominal shape, with approximate local sections for flexible surfaces. A contact target is not a constraint on motion. No measured object offset or rollout feedback enters the fit.
3. **HuRo + IK** adds a regularizer on finger closure from the upstream [HuRo Stage 8 trajectory solver](https://github.com/3587jjh/HuRo/blob/082fb40e4e2e4304ccf82d53fdaf36747bc32d75/pipeline/retargeting/retargeter.py). We convert each benchmark hand into a wrist-rooted URDF and check its forward kinematics against MuJoCo. The retargeter fits the wrist and corresponding fingertip landmarks for two selected RGB frames per clip. It uses the thumb and index for Dex1, adds the middle finger for Dex3 and uses all five fingers for BrainCo. The two joint solutions are averaged to give a posture prior. A fixed wrist frame removes camera translation and alignment costs. Time smoothing is isolated within each pair. This benchmark does not estimate a world-frame trajectory or imitate full-body motion.

The five excerpts use local CPU MediaPipe world landmarks. They are wrist-relative estimates. HuRo stages 1–7 and the robot overlay are not run. Two frames cannot capture the full manipulation. P123 mirrors one observed hand across the pouch and uses Pure Harmony footage as a proxy. P062 uses Chips Oman shelf fronting as a proxy for a Lay’s bag transfer. P118 flavor and P046 pasta cut are unverified. See [clip hashes and excerpt-relative times](../strategies/excerpts.json).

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
python contact_plans.py
python browser_contacts.py
python primitives.py
python strategy_sweep.py
python verify_strategies.py --record
```

For existing HuRo stage 4 or later Parquet data, install pyarrow in the HuRo environment. Replace each excerpt path and SHA-256 with the Parquet file path and its digest and add `"rows": [i, j]` and `"side": 1` for the right hand or 0 for the left. The reader requires the HuRo hands struct with valid kpts3d. Preserve the same number of selected frames per SKU. Review the visual match and update source metadata before changing any public references. The published grid and validator expect two frames.

Use the existing release instructions for baseline checks, web model hashes and deployment. The release gate validates stored trials, source hashes and plans. It does not run the entire dataset in CI.
