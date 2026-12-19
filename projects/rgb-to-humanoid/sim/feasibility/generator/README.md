# Reproduce the hand sweep

Run inside the website checkout, from this directory, with Python 3.12.
Use a clean virtual environment and install requirements.txt. The generator reads the sibling simulator XML, mesh files, visual manifests and reviewed retail/task.json. The current rig reads ../hands.json, including the fingertip poses. tips.xml is a legacy reference.

### Corrected rig

The source revision is 37e8cf528f1e2bded0cd615b63b7b66b6881b3cc of unitreerobotics/unitree_ros.
The manifest is checked in. To extract again, supply the matching recursive Git tree JSON and URDFs in this order to import_hands.py: g1_29dof_mode_15_with_dex1_1, g1_29dof_with_hand, g1_29dof_mode_15_brainco_hand. It checks Git blob hashes. The BrainCo wrist mesh is byte-identical to Dex1’s 5010 wrist. The palm and tips share their parent body transforms. run.py uses the thumb box from g1_29dof_with_hand.xml and the URDF range. Joint setpoints are rate-limited every 5 ms. Actual velocities are logged separately. Servo gains, damping, rotor armature and contact compliance are assumptions.

From generator, with python on PATH, run

```sh
python verify_hand.py
mkdir -p /tmp/grasp-logs
bash rerun.sh cans /tmp/grasp-logs
bash rerun.sh petites
python audit_trials.py
```

The audit writes current-audit.csv and checks.json for the UI. Pass an archived feasibility directory to audit_trials.py to also compare against its original results in hand-audit.csv. The public baseline was revision 9fd2e65. The paired raw statuses are separate from the dashboard eligibility filter. A speed warning compares driven joint rates to URDF limits. A timestep disagreement compares the RGB pass flag at 1 ms and 0.5 ms. Avoid mixing runs when refreshing this dataset. Recompute all dependent maps and checks before publication.

    python generate.py can.json
    python verify.py ../cat-can

For another cylindrical SKU copy can.json, set a unique lowercase ID, product URL, dimensions, provenance and test arrays. Include zero in offsets_mm. Change clip_event and the source recording in the viewer for another reference. The current trial expects a second-level stack. Tune each preset to the new size before freezing it. The wrist center is the intended can center in the local right wrist frame (meters), tilt is in degrees. The motion starts 70 mm above pickup. This is a fixed-orientation fixture, not a self-planning robot. Add the ID to ../catalog.json after validation. Each sweep writes the mesh, hand-independent mask, per-hand collision hulls, frame tracks and map.json. Do not substitute package mass for filled unit weight.

To add a hand supply a right wrist subtree, local STL transforms and actuator limits. Register it in run.py and configure the corresponding hand preset, joint coupling, exclusions and orientation. Audit open and closed collision envelopes, joint directions and physical force limits. The UI enumerates manifest hands automatically. Validate against hardware before interpreting results as hardware feasibility.

## Paired position-adaptive sweep

    python compare.py beef-pate.json
    python verify.py ../beef-pate/adaptive

The comparison regenerates each fixed replay and checks every frame and metric against the stored baseline before generating the adaptive counterpart. Centered results must match. The adaptive planner measures the simulated item and support XY once at initialization. It changes wrist translation from approach to placement only. No mass, friction or outcome is used for planning. Compare by case ID in paired.csv. Exact simulated poses exclude localization error.

## RGB strategy

Run python rgb_sweep.py, python verify.py ../beef-pate/rgb and python stability.py.
vision.py renders an empty-hand staging view for each pickup displacement and adds independent seeded sensor degradation per condition. The estimator receives only pixels, calibrated rig constants, and nominal can dimensions. Inputs are retained as PNG. Each hand gets the same image per condition. Do not interpret the errors as real camera performance. The detector assumes two isolated gold lids with pickup on the left.
reflex.py consumes simulated tactile samples and changes only BrainCo finger targets. The ablation repeats every BrainCo trial with feedback off. Trial status is computed independently from physics telemetry. comparison.csv includes the original case columns, fixed and exact statuses, RGB outcome, errors in mm, peak slip in mm/s over 600–2250 ms, normal load in N, trigger and last-contact times in ms and the no-feedback control. map.json stores time series at 40 ms intervals. stability.csv is the smaller-step repeat.

### Profiled Fancy Feast comparison

Keep the cylinder baseline in ../beef-pate. With Pillow installed and
the original Walmart photo at ../beef-profile/front.jpg, run from this directory

```sh
python generate.py beef-profile.json
python visual.py
python compare.py beef-profile.json
python rgb_sweep.py beef-profile.json
python stability.py beef-profile
python geometry_report.py
```

The measured image coordinates in visual.py and the contact dimensions in
can_profile.py are specific to this package. See ../method.html for assumptions.

### Wrap a cylindrical SKU

Search manufacturer and retailer galleries by unit UPC and full variant.
Review each image for matching formula, size and revision. Prefer direct
photos. Label a panel reconstructed from marketing artwork as estimated.
Keep images next to label.json. Record original URLs, file hashes and
ordered sectors spanning exactly 360 degrees. For flat artwork supply
[left, top, right, bottom] in a normalized 480 × 480 reference. The photo
projection in visual.py is calibrated specifically to the Walmart front.
Recalibrate it for a different package. Run python visual.py and inspect
the front, rear and seams in the catalog. Confirm that text reads left
to right and the model bounds are unchanged. Only change collision data
when geometric measurements justify it.

### Find and select product images from a shelf SKU

1. Have a web-enabled agent inspect the frame, form a query from brand, line, flavor, preparation and size, and search retailer and manufacturer listings. Resolve unit UPC separately from multipack codes. Retain candidate status if the shelf barcode is unreadable. Check dimensions and document any transferred task or physical assumptions.
2. Copy ocean-gallery.json and ocean-pate.json for the new ID. Use the manufacturer's formula code. Search for the full query on Chewy, open the matching page and collect its gallery images. For the browser search tool, collect all carousel image references on the matching product, resolve links, deduplicate, and use original resolution. Save the page as gallery and cache the image URLs in extra_images. Do not supply preferred image indices. The local selector also queries six Kroger views directly by UPC.
3. On macOS with Swift and Apple Vision run the following from generator. The image search does not require a paid model key. The broad web lookup above requires the agent. For a fresh gallery the script reads accessible Chewy image links and falls back to the saved gallery hits if unavailable. Keep a copy of the last verified asset before updating an existing item.

```sh
set -e
python find_images.py ocean-gallery.json
python visual.py ocean-pate
python generate.py ocean-pate.json
python compare.py ocean-pate.json
python rgb_sweep.py ocean-pate.json
python stability.py ocean-pate
for folder in ../ocean-pate ../ocean-pate/adaptive ../ocean-pate/rgb
do
    python verify.py "$folder"
done
```

Read selection.json for candidates, matching words, exclusions and checksums.
The front must match every configured OCR term and pass a gold-pixel threshold.
The panel must match ingredients, analysis and the formula code.
Rank by pixel dimensions then gold coverage. Missing roles stop the build.
Review the selected views, projection and dimensions before publication.
This selection rule and UV template target the same gold 3 oz product family.
A new shape or gallery layout needs separate calibration.

### Petites twin pack

Run `sh tray_workflow.sh` from this directory for the matched 243 trials, planner search, image selection, asset export and half-step repeat. This uses the candidate UPC identified from retailer research. The Kroger gallery is queried by UPC with a second flavor as a negative control. OCR and a blue-coverage test select the lid image. The largest blue contour anchors the two foil UV maps. No backside photograph was available.

The model is an intact rigid pack. tray.py supplies common vertices for five convex collision parts, the renderer and the staging camera. Set dimensions there before adapting to another tray. plan_tray.py uses the existing joint presets as seeds, rotates the jaw grasp across the narrower dimension and searches center and closing commands at a held-out friction value. It scores stable stacks, rejects collisions preferentially, then considers hold time, lift, error and penetration. The planner assumes an aligned tray at pickup. Validate different initial yaw angles separately. The same 90 candidate results are in ../petites/planner.json. Never use these synthetic outcomes as rated hardware limits.

BrainCo calibration uses robust_plan.py (SciPy Halton sampling, separate 90 g conditions, noise and timestep variation). The frozen brainco-profile.json and brainco-tray.json contain the finalists used by the planners. Run tune.py to compare feedback settings, then regenerate the maps using the frozen commands. After stability.py and audit_trials.py, run feedback_report.py ARCHIVE with the same archived feasibility directory. This checks identical camera inputs, trial parameters, unchanged Dex results and off-control actuator efforts. feedback.csv uses prior/off/on for eligible stacks and *_raw for unfiltered outcomes. Both new branches have 0.5 ms repeats.

## Single-hand package benchmark
From this folder, run the following for each BAG value, p123 and p062, on MuJoCo 4.1.0:

    export BAG=p123 OPENBLAS_NUM_THREADS=1
    python bag_sweep.py && python bag_check.py && python bag_forces.py

The two references differ from the target variants. At 36m37s in _ryycjlQ6cU, a person supports a red Supreme Source bag and lowers it toward the shelf. At 11s in GQEb1YL2xhk the person handles Chips Oman behind a rail. These informed a standardized grasp, lift, transfer and release sequence. No metric pose or material properties were inferred from these clips. Neither test models a second hand or a shelf rail. The centered fixed path uses the benchmark finger setpoints with the closure axis aligned to bag thickness. The height sweep changes the nominal pinch point, offset shifts the object at initialization. The reach is a Cartesian wrist rig, not a walking G1.

The free MuJoCo flex uses 90 equal-mass vertices and 240 tetrahedra, a 4 mm contact radius and the discrete integrator for elasticity. The surface is a proxy for the filled package, with homogeneous effective Young's moduli of 30 and 4.5 kPa respectively. Neither stiffness nor damping is calibrated. Self-collision, trapped air, granule motion, buckling film, breakage and package damage are not evaluated. Do not extrapolate to hardware.
P123 uses net contents, 2.268 kg. The envelope is an estimate, including a tapered shoulder. Front reference https://m.media-amazon.com/images/I/71qJKaKwbxL.jpg from https://www.amazon.com/dp/B0F7BVYC7N .
P062 uses Target package metadata 7.56 x 3.08 x 13.59 inches and 0.51 lb, rounded to 231.33 g. Reference https://www.target.com/p/-/A-47085532 and front https://target.scene7.com/is/image/Target/GUEST_6cc1225c-3cb5-4183-822f-e8d1723a20c0 . Rear and side faces use a plain color.

Every condition is run at 1 and 0.5 ms with 200 Hz control. Inspect result flags before aggregating. Speed ratios use driven joints sampled at 1 ms, force peaks and clearance at 5 ms. The inversion check covers 50 ms replay frames of the primary run only. A flag excludes the case from both counts. The replay stores link poses, deforming nodes, contact locations and normal load. support.csv gives the signed upward force applied by hand contacts in the default comparison condition only.

## Matched alternative strategies

Keep the published original files unchanged. For each package use the same environment as above and run

    export OPENBLAS_NUM_THREADS=1 BAG_NEW=1
    export BAG=p123   # then repeat with p062
    python verify_bag_tools.py
    python bag_sweep.py && python bag_check.py && python bag_forces.py && python bag_report.py

The revised directory holds the frame data, checked results, hand metadata and matched comparison.csv. Join by hand, nominal grasp height in mm, hand friction and Y offset in mm. Each configuration gets one deterministic trajectory and a smaller-step repeat. Before comparing check flags on each side. A flagged result is excluded from lift and placement totals, but remains one of 27 trials. "held" counts primary samples with clearance above 20 mm and at least two loaded original links. "supportSamples" counts bilateral contact or pad contact during transfer regardless of clearance. Peak force is summed normal force. Signed vertical force traces are separate. The final clearance threshold is 5 mm and max absolute nodal velocity must be below 0.1 m/s. These thresholds are unchanged.

P123 uses two position-controlled Cartesian wrist rigs. The additional hand reflects the reference hand across X, including collision vertices, body frames, inertia and joint axes, with equal speed and effort limits. The X center spacing is 114 mm for Dex1 and 104 mm for Dex3 and BrainCo. Finger target excursions from open are multiplied by 1.32, 1.8 and 1.0 respectively, before applying existing range and slew limits. Both hands can collide. No full torso, arm links, joint reach or balance controller is involved. Successful trials cannot establish G1 reachability.

P062 keeps the original collision meshes and adds separate 6 mm thick shoes on 2, 3 or 5 distal links. See bag_tools.py for dimensions and mounting transforms. A 1,100 kg/m³ mass estimate, passive 1,800 N/m spring, 6 N·s/m damping and nominal 4 mm slide travel model the proposed hardware. The surfaces retain original contact properties. Shoes and parent links count as one link for the hold test. Finger target excursions are 0.61, 0.76 and 0.86 times the original. The wrist releases 10 mm higher. Neither deformation nor slip is inferred from real tactile sensors.

Both revisions split the 240 mm transfer into two overlapping 120 mm smooth ramps starting at 1.16 and 1.50 seconds, lasting 0.73 seconds each. The scoring window, duration and 105 mm lift target are unchanged. Settings were piloted at 255 mm, μ 0.65 and zero offset. This is an in-sample comparison of complete strategies, not an isolated causal estimate of hardware changes. Mesh inversion checks cover saved frames only. No object actuator, weld, mocap or applied lift is used.

## P062 affordance search

From this directory with MuJoCo 4.1.0, run

    python discover.py && python verify_discovery.py

This rebuilds p062/discovery including map.json, results.csv and 270 primary replays. The Heatmap tab reads those files and the unchanged P062 wide-pad rig. Trial IDs follow hand, target, friction, offset. All lengths in the target pair and reference mesh are meters. The CSV uses mm for x, height, offset, lift, overlap and error. Side is the signed X approach origin (0 for top). The target is a command in the nominal bag frame. The Y perturbation moves the bag without moving the target.

The sampler pairs opposite surface points along matching vertical mesh edges. Four normalized bands and three interior columns are a search prior for this package. The center column is omitted for lateral approach because it requires reaching through the body. No video-derived grasp coordinates, manual per-hand annotations or learned score are used. The rig rotates after pad mounting and the commanded retreat follows the approach axis. A single common landing goal is used for all sites. Compare against other sites in this sweep, since its target positions differ from the original 81-case grid.

The browser ranks sites by placement count, then verified lifts, then fewer reviews, always with nine conditions. The example at a site favors placement, lift, sustained hold and lower final error. No held-out estimate or continuous prediction is implied. The visualization shades neighborhoods only for readability. Span is the Euclidean distance between the two interpolated material points in each replay frame. No model of tearing, isolated seam pinching, damage, or floor scooping is included. Inverted elements, overspeed or timestep disagreement warrant review and never count as successful observations.

## Five-item catalog

For P062 and P010, identify the exact pack size before matching the two full-package views. Check the front against the label weight and the back against the design, nutrition panel and barcode. Reject lifestyle scenes, old/new comparisons and isolated panels. Target image IDs below use https://target.scene7.com/is/image/Target/ followed by the ID. Catalog dimensions come from the package_dimensions field and are approximate. Preserve the existing trial mesh in the heatmap. packages.js uses separate hand-fitted profiles and deforms the P062 visual surface by interpolating recorded node displacements.

- P062 Target 47085532, GUEST_6cc1225c-3cb5-4183-822f-e8d1723a20c0 and GUEST_c4d7efb4-b9ac-4969-ad0c-f7add695a122.
- P010 Target 13327690, GUEST_72270b28-d278-4fee-93f6-78ed1514e45b and GUEST_0ffaf1ca-c5b4-4c89-8350-006862c439e9. One bag.
- P046 pOpshelf SKU 27091701, UPC 024094070343. Six Kroger views at https://www.kroger.com/product/images/xlarge/front/0002409407034 with front replaced by each face name.

P046 and P010 are catalog references only. Neither has an inertial model or contact trials.

## Retail release checklist

Use inventory.json as the public inventory. Its approved SKU and ASIN pairs must match the local SKU lab product list. New entries need product identity, dimensions source, linked package views and checksums. Disclose missing views. Record partial products as catalog only, with an empty trials field. Run from generator with the project's Python environment.

    python catalog_gate.py --local --write

The catalog, bag and can selectors consume the same generated inventory.js. Validate a new version in the browser by opening every SKU, rotating each model, then switching to a different SKU. Verify that both trial menus expose every entry and that catalog-only items lead to product information. A valid checksum establishes file identity only. Before accepting artwork, visually verify flavor, pack size, front, back and any unobserved panels.

### P062 physical model changes

    python surfaces.py
    python pillow_sweep.py
    python release_checks.py --local --record

Use --record for an audited new physics release only. Run the following before publishing subsequent website changes. Omit --local for a standalone checkout without the private database.

    python release_checks.py --local

This command fails on missing SKU or image provenance, mismatched input hashes, unexpected hand or solver changes, stale surfaces, missing paired conditions or incorrectly classified trials. It is a local preflight, not a GitHub push restriction. Keep visual asset changes separate from collision and material revisions. Changing images alone cannot establish a physical improvement. Preserve original data and rerun after changes to geometry, mass, stiffness or controls.

The rounded candidate uses 5 x 3 x 7 vertices, 288 tetrahedra, reflected face diagonals, a shorter axial span near each seal and curved corners. Same total mass split uniformly across nodes and 4 mm contact radius. The terminal element stiffness tensors are multiplied by 3 to represent reinforced ends. This is an uncalibrated sensitivity test. The interior retains 4.5 kPa. No trapped air model, individual chips, rupture, shelf rail, real wrist compliance or physical crush limit. Never use this benchmark as a hardware acceptance test. Measure a sealed bag and fit static compression, slip and recovery curves before deployment.

Use paired.csv for like-for-like review rates. rounded_review_50ms uses the saved primary frames like the original. Dashboard decisions additionally reject any signed tetrahedral inversion sampled every 5 ms during either rounded solve. Report review volume separately from misses. Use the same hand, site, friction, offset and frame for comparisons. If an inversion or timestep mismatch occurs, mark it for review rather than labeling the hand incapable. Original and rounded meshes are displayed from their boundary triangles. Textures do not determine collision geometry.

With Playwright and Chrome installed, run the browser check against the website root, first on the local server and again on the deployed site. It checks actual catalog and trial dropdowns, rear-view navigation, published model comparisons, error events and mobile overflow.

    node verify_site.mjs http://127.0.0.1:8954
    node verify_site.mjs https://xiaohu.info

## Automated mesh review and deployment

The GitHub workflow in .github/workflows/retail.yml runs for master, the release branch and pull requests into master. Only a passing master run may upload and deploy its checked Pages artifact. It checks the commit again before deploying. For a local reproduction, serve the repository root on port 8954 and run these commands in generator.

    python catalog_gate.py --local --write
    python fidelity.py http://127.0.0.1:8954 --record
    python packaged.py
    python verify_packaged.py --record
    python release_checks.py --local
    python fidelity.py http://127.0.0.1:8954
    node verify_site.mjs http://127.0.0.1:8954
    node verify_packages.mjs http://127.0.0.1:8954

Use --record only to commission new inputs after visual review. New products start in inventory.json without a trials path. Enable trials after verifying their results and rebuild inventory.js. The agent checks the signed-off mesh inputs before choosing a benchmark. A missing or changed model must go through review. The browser renders unlit orthographic views of the catalog model, preserving aspect ratio. A slight elevation matches the can photo. Require silhouette intersection over union of at least 0.80, normalized blurred color mean absolute error at most 0.20, and modeled dimension error at most 6% relative to the declared geometry. The P010 and P046 compiled collision projections must overlap front and side silhouettes by at least 85%. GitHub repeats the checks on the built website. These are engineering regression thresholds for these assets. Source photos are also used for textures, so this does not independently validate real-world geometry or mechanics.

P010 is a single 4.47 oz rice cake package. The 140.61 g gross mass uses Target's 0.31 lb listing. Its approximately 96 mm stack comes from image proportions, smaller than the shipping envelope. The two-axis passive joint approximates wrapper bending. There is no fracture or crush model. P046 uses the 132 × 79 × 183 mm pOpshelf envelope, 453.59 g net and an assumed 30 g carton. The rigid box does not buckle. P123 uses both views from https://www.chewy.com/supreme-source-grain-free-chicken/dp/2935990. Its visual gussets interpolate the existing simulation, without changing the tested model.

The two new grids sample ten shape-dependent sites, three contact friction settings and three offsets per stock hand. The wrist approaches for 1.45 s, closes for 0.4 s, lifts 105 mm and transfers 240 mm. An obstructed approach triggers withdrawal. Joint targets are slew-limited with a tracking error bound. No weld, object target, external force or kinematic object motion. Review rejects any driven-joint overspeed sampled at 1 ms or mismatched outcomes at the two timesteps. A placement must clear 20 mm with two loaded links for 145/160 transfer samples, remain below 2 mm hand overlap, land within 25 mm and settle upright after release. These wrist-only simulations do not establish hardware feasibility.
