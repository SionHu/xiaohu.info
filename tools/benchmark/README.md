# Carton RGB reconstruction benchmark

The milk-carton transfer occurs at about 7–16 seconds in the HOT3D Explorer RGB preview for P0010_41c4c626. The input has SHA-1 c47f9089d9c944b45592672cb3d2455bcdab1bf4. Use the preview before resizing or trimming. This prototype uses only RGB and explicitly assumed dimensions. The source annotations and robot evaluations do not enter the fitting input.

Install NumPy, SciPy, OpenCV, PyCOLMAP, and MuJoCo, and fetch the kuka_iiwa_14 folder from MuJoCo Menagerie. From the repository root:

    python tools/benchmark/recover_cameras.py source.mp4 ./scratch --focal 315
    python tools/benchmark/reconstruct_carton.py ./scratch ./fit
    python tools/benchmark/run_carton.py /path/to/kuka_iiwa_14 --spec ./fit/scene-fit.json --output ./run

Use an empty scratch directory. The camera stage decodes 49 frames, masks the foreground, estimates camera motion with CPU SIFT, fits static tracks with COLMAP, and retains a fixed focal prior. The metric fit robustly fits a rectangular table to annotated frames, corrects camera translations against that table, fits the stool rim constrained to a horizontal plane, backprojects annotated endpoint centers, and estimates visible carton-face poses. The 64 cm tabletop width and carton dimensions are assumptions. The image-space errors and across-view spread measure internal consistency. Validation leaves each endpoint mark out of its own position estimate, while reusing the background camera fit for that frame.

The actuator benchmark solves an endpoint-driven iiwa and parallel jaw trajectory. It calibrates the grasp-relative object pose in nominal simulator runs and keeps the resulting control trajectory fixed for the offsets. The live player starts from a reset state and sends joint controls at each step. The carton and arm evolve under MuJoCo. Native trials report contact, endpoint and axis errors, target support, and obstacle contact. The hypothetical pickup offsets are explicit simulation stress cases, not physical sensor error.

To publish, copy scene-fit.json, reconstruction.json, milk-front.jpg, table-surface.jpg and the three linked overlays from the fit output to projects/rgb-to-humanoid/sim/benchmark. Copy carton.xml, control.bin and trial.json from the run output to the same directory.

The independent evaluator takes frozen RGB output and the isolated HOT3D
ground-truth archive with the BOP model bounds. Its report records the
SHA-256 of the frozen inputs. It uses native RGB frame order, the 90-degree
preview rotation, nominal camera extrinsics, and the object model's geometric
center. None of its files is read by the reconstruction or controller.

    python tools/benchmark/evaluate_hot3d.py ./fit/reconstruction.json ./evaluation ./pose-audit.json

fit_carton_surfaces.py provides a second development fit from RGB-visible
planes. It is kept separate from the released world-space scene and from
the first audit, since the same clip had already been inspected for errors.
