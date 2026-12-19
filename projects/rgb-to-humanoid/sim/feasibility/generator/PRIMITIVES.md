# Reference grasp benchmark

Open [Grasps](https://xiaohu.info/projects/rgb-to-humanoid/?scene=retail&mode=editor). Select a product and a target. Drag to orbit. Choose **Place**, then click the package to project a target onto its vertical center plane. The markers show intended regions across its depth. The numeric coordinates are millimeters from the bottom center. Side encodes top (0), left (−1) or right (+1).

Use **Duplicate** to add a named variant, **Restore** to recover a reference target or **Delete** to remove a duplicate. Edits persist in this browser. They immediately hide the old score and closure view for that target.

## Run on the website

Select **Run all three hands** for the active target. Three browser workers each run nine independent conditions at both 1 and 0.5 ms. The solver uses MuJoCo 4.1.0 WASM, the exported MuJoCo XML, controller keyframes and existing force limits. The page stays interactive. Keep it open while testing. Cancel discards partial trials. Flex models can take several minutes. Only complete reports are saved locally, keyed by product, target and approach. Download the report to keep it outside the browser. The closure preview is from the 1 ms run at μ 0.35 with zero offset.

Browser and published native results are separate. Small numeric differences can affect contact and stability, even at the same settings. Compare the condition grid before drawing conclusions. Use the Python runner for native replication. To refresh browser inputs after changing the physics or controllers, run `python export_web.py` from the generator directory and validate again. After browser tests pass, run `python verify_web_models.py --record` to save the reviewed input hashes.

## Local test

In a checkout of SionHu/xiaohu.info with Git LFS assets available, use Python 3.12. Select **Export JSON** in Grasps, then run the following from the repository root, substituting your downloaded file.

```sh
cd projects/rgb-to-humanoid/sim/feasibility/generator
python -m pip install -r requirements.txt networkx
python primitives.py "$HOME/Downloads/p062-grasps.json"
```

Use **Load results** with the resulting `p062-grasps-results/p062.json` on the same SKU with the same drafts. Loading stays local. Custom results are unverified and visible for the current page session. The overview uses only published data. Closure previews are available for published and browser runs. No files are uploaded and the public site has no physics job server.

## Test definition

The reference set is in `../primitives/sites.json`. The intended contact height, lateral center and approach determine wrist targets. Each hand retains its existing open and close postures. Grasp names describe the intended contact, without requiring a finger to touch that point. There is no grasp search, attachment or object servo. These are hand fixtures with actuated wrists, without whole-body reach, neighboring packages or retail shelf clearance.

- P123 uses two mirrored hands with 52 mm center offsets per side for Dex3 and BrainCo, 57 mm for Dex1. The top approach varies height. A pass also requires bilateral contact in at least 145 hold samples at both timesteps.
- P062 uses the reinforced 105-node elastic bag and the existing compliant pads. Shoulder and seal are overhead, the third target is lateral.
- P118 uses the 95.25 g profiled beef can and varies top closure height. It must stack onto a second can 180 mm away. Offsets run along Y, the second coordinate of the final free joint. The actual gross mass is unknown.
- P010 uses the rigid stack and passive wrapper joint. P046 uses the rigid carton. Both include a lateral grasp.
- All non-can tasks transfer 240 mm with depth offsets. Nominal hand friction settings are 0.15, 0.35 and 0.65. MuJoCo combines the participating surface properties during contact. Offsets are −10, 0 and +10 mm. Speed excess, inconsistent outcomes or flex inversion exclude a pass. The physical parameters remain estimates.

Hand at closure shows the 1 ms run at 0.35 and zero offset, even when a different cell is selected. The snapshot generator repeats the nominal run and checks its lift and status against the full grid. Orange markers show sampled contacts. All results provides the counts across products. No pass establishes real-world reliability and a miss does not prove physical impossibility.

## Rebuild the reference set

Run `python primitives.py`, then `python primitive_preview.py` and `python verify_primitives.py --record`. If a target changes, supply a matching new closure frame before release. Commit the reports and manifest with the inputs. CI validates hashes and outcomes, then tests editing and previewing in Chrome.
