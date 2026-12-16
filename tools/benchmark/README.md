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

The optional rgb_metric_depth.py experiment compares an RGB-only depth prior
against the geometric fit. Clone Microsoft MoGe, use MoGe-2 vits-normal
weights, install its inference dependencies, and point PYTHONPATH at the
clone. The estimator rectifies fisheye RGB with the same 315 px focal prior
and samples visible object surfaces at the annotated pixels. The output
contains surface points. Surface-depth estimates must be converted to
object centers before comparing them to the object-center audit.

## A measured scale anchor for new Walker footage

The strict HOT3D path can continue to use the assumed focal length and estimated
table size. For a measured Walker capture, place a stationary AprilTag 36h11
with a measured black-border width in the scene. Walk sideways briefly so
the same corners are visible from several different positions.

Camera calibration, when available, is passed as JSON with imageSize
[704,704], colmapModel, and params in COLMAP order. It is an optional
hardware input for the calibrated track. For the AprilTag, make sure the
marker is within the feature mask by setting the cutoff appropriately.

    python tools/benchmark/recover_cameras.py walker.mp4 ./walker-fit --calibration camera.json --mask-cutoff 600
    python tools/benchmark/anchor_rgb_scene.py ./walker-fit/camera-model ./walker-fit/images ./metric-cameras.json --tag-id 7 --tag-width-m 0.16

Use your measured border width in the command. The anchor estimates the
RGB-to-metric similarity using tag corners and scores reprojection on
other frames. It rejects weak baselines. Passing the tag check verifies
the scale anchor in the observed shots, with object poses, contact geometry,
and robot-frame calibration requiring their own validation.

    python tools/benchmark/smoke_scale_anchor.py ./synthetic-anchor-test

The synthetic smoke test covers rendered tag detection, similarity recovery
and a 2.7× scale change. It is a software test and provides no performance
claim for Walker recordings.

## HOT3D measured reference comparison

The separate reference path deliberately reads HOT3D object tracks, camera poses,
and CAD meshes. This is a physical-execution benchmark with measured input
poses. The strict RGB-only results and their metric audit stay unchanged.

For P0010_41c4c626, recover camera-model coordinates for the annotated frames,
rectify the Explorer preview with nominal intrinsics, and build the scene:

    python tools/benchmark/rectify_aria_preview.py ./evaluation/camera_models.json ./fit/images tools/benchmark/carton-landmarks.json ./rectified
    python tools/benchmark/build_hot3d_reference.py ./evaluation ./rectified ./reference
    python tools/benchmark/run_carton.py /path/to/kuka_iiwa_14 --robot gantry --spec ./reference/reference-scene.json --output ./reference/gantry

The auxiliary evaluation folder contains the HOT3D annotations, BOP model
bounds, and the milk carton and contextual CAD meshes. Only the measured
reference track reads these data as reconstruction inputs. The scene origin
is arbitrary. The 3D tabletop collision footprint includes the resting
props and the stool height uses the resting carton's underside. Objects in
recorded playback are aligned to the archived Aria RGB timestamps.

For the three additional measured scenes, pass the extracted annotation
archives and the matching BOP assets to other_hot3d_reference.py:

    python tools/benchmark/other_hot3d_reference.py desk ./hot3d-reference ./bop-assets ./desk
    python tools/benchmark/run_carton.py /path/to/kuka_iiwa_14 --robot gantry --spec ./desk/reference-scene.json --output ./desk/gantry

Supported names are kitchen, desk and birdhouse. Task times are explicit in
the source. The model fitting uses recorded pickup and goal poses, plus a
collision-safe waypoint near the recorded raised position. Recorded playback
shows all available object tracks for the excerpt. The simulated gantry
moves only the chosen task prop. Other props contribute static collision
geometry. The support heights use tracked object undersides; support
footprints remain approximate. The contact-driven result is evidence of a
simulation transfer and does not establish real-world robot accuracy.

For an arbitrary measured stationary edge instead of an AprilTag, use:

    python tools/benchmark/anchor_known_segment.py ./walker-fit/camera-model ./edge-pixels.json ./metric-cameras.json --length-m 0.42

The JSON keys are selected frame filenames. Each value is the same two
ordered edge endpoints in pixels. Record several viewpoints and measure
the real edge for that recording. The tool rejects weak baseline and
reports held-out reprojection and leave-one-view-out scale stability.

For a checkerboard video captured with the same Walker RGB settings:

    python tools/benchmark/calibrate_walker_camera.py checkerboard.mp4 ./camera.json --columns 9 --rows 6 --fisheye

The corner counts are internal intersections. Use the fisheye switch for
a fisheye camera, or omit it for a standard perspective camera. Then call
walker_metric_capture.py with the calibration and either a measured edge or
AprilTag to register the video and score the metric scale anchor.
