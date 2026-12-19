# Reproduce the hand sweep

Run inside the website checkout, from this directory, with Python 3.12.
Use a clean virtual environment and install requirements.txt. The generator reads the sibling simulator XML, mesh files, visual manifests and reviewed retail/task.json. tips.xml contains the five fixed BrainCo tip transforms from the original URDF.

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
