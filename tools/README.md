# Rebuild the robot and HOT3D excerpts

Install Python packages mujoco, numpy, scipy, and trimesh. Use the BSD-licensed
kuka_iiwa_14 directory from MuJoCo Menagerie as input.

    python tools/build-kuka.py /path/to/mujoco_menagerie/kuka_iiwa_14
    python tools/build-hot3d-excerpts.py

The first script fits two iiwa arms to the published G1 wrist trajectories and
keeps the matching gripper joints. The second uses the estimates in
hot3d-excerpts.json, authored against the listed Explorer RGB previews.
It builds physical props and independently fits each of the six robot/hand
combinations. The printed median and P95 residuals measure wrist or gripper
positions against the authored targets.

The browser loads one variant. Episode media live under
projects/rgb-to-humanoid/sim/episodes/<scene>/RGB.mp4. Verify the input SHA-1
before cutting the clip at its specified offset and duration. The deployed
excerpts are downscaled to 720 pixels wide without audio.

These are kinematic fits. RGB reference mode drives authored object poses, while
Free play lets props move under physics. A low residual alone does not verify
contact, collision clearance, or task success.
