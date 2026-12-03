"""Custom NVIDIA Warp kernels for mujoco-warp v4 vectorized reward & stability computation.

Operates directly on Warp / PyTorch tensors (CUDA or CPU) with zero host round-trips,
compatible with mujoco-warp==4.1.0 device arrays (qpos, qvel, qfrc_actuator, xpos).
"""

from __future__ import annotations

import math

import torch
import warp as wp

_WP_INITIALIZED = False


def ensure_warp() -> None:
    global _WP_INITIALIZED
    if not _WP_INITIALIZED:
        wp.init()
        _WP_INITIALIZED = True


@wp.kernel
def _torque_vel_penalty_kernel(
    act_force: wp.array2d(dtype=float),
    joint_vel: wp.array2d(dtype=float),
    out_torque_sq: wp.array(dtype=float),
    out_jvel_sq: wp.array(dtype=float),
    num_joints: int,
):
    row = wp.tid()
    t_sum = float(0.0)
    v_sum = float(0.0)
    for j in range(num_joints):
        f = act_force[row, j]
        v = joint_vel[row, j]
        t_sum += f * f
        v_sum += v * v
    out_torque_sq[row] = t_sum
    out_jvel_sq[row] = v_sum


@wp.kernel
def _com_stability_margin_kernel(
    com_xy: wp.array2d(dtype=float),
    com_vxy: wp.array2d(dtype=float),
    com_z: wp.array(dtype=float),
    plateau_radius: float,
    gravity: float,
    out_margin: wp.array(dtype=float),
):
    row = wp.tid()
    z = wp.max(com_z[row], 0.15)
    omega0 = wp.sqrt(gravity / z)
    cp_x = com_xy[row, 0] + com_vxy[row, 0] / omega0
    cp_y = com_xy[row, 1] + com_vxy[row, 1] / omega0
    cp_r = wp.sqrt(cp_x * cp_x + cp_y * cp_y)
    out_margin[row] = plateau_radius - cp_r


@wp.kernel
def _contact_heatmap_kernel(
    pos_xy: wp.array2d(dtype=float),
    impulse: wp.array(dtype=float),
    max_radius: float,
    radial_bins: int,
    angular_bins: int,
    grid: wp.array2d(dtype=float),
):
    idx = wp.tid()
    imp = impulse[idx]
    if imp <= 0.0:
        return
    x = pos_xy[idx, 0]
    y = pos_xy[idx, 1]
    r = wp.sqrt(x * x + y * y)
    r_bin = int(wp.clamp(r / max_radius, 0.0, 0.9999) * float(radial_bins))
    angle = wp.atan2(y, x) + 3.141592653589793
    a_bin = int(wp.clamp(angle / 6.283185307179586, 0.0, 0.9999) * float(angular_bins))
    wp.atomic_add(grid, r_bin, a_bin, imp)


def _wp_device(tensor: torch.Tensor) -> str:
    if tensor.is_cuda:
        return f"cuda:{tensor.device.index or 0}"
    return "cpu"


def compute_torque_and_vel_penalties(
    act_force: torch.Tensor,
    joint_vel: torch.Tensor,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Compute per-robot sum(actuator_force^2) and sum(joint_vel^2) using a Warp kernel."""
    ensure_warp()
    act = act_force.contiguous().to(dtype=torch.float32)
    vel = joint_vel.contiguous().to(dtype=torch.float32)
    rows, joints = act.shape
    dev = _wp_device(act)
    out_t = torch.empty(rows, dtype=torch.float32, device=act.device)
    out_v = torch.empty(rows, dtype=torch.float32, device=act.device)
    wp.launch(
        _torque_vel_penalty_kernel,
        dim=rows,
        inputs=[
            wp.from_torch(act),
            wp.from_torch(vel),
            wp.from_torch(out_t),
            wp.from_torch(out_v),
            int(joints),
        ],
        device=dev,
    )
    return out_t, out_v


def compute_com_stability_margin(
    com_xy: torch.Tensor,
    com_vxy: torch.Tensor,
    com_z: torch.Tensor,
    plateau_radius: float = 3.0,
    gravity: float = 9.81,
) -> torch.Tensor:
    """Vectorized Capture-Point margin to the hill plateau edge (positive = inside plateau)."""
    ensure_warp()
    xy = com_xy.contiguous().to(dtype=torch.float32)
    vxy = com_vxy.contiguous().to(dtype=torch.float32)
    z = com_z.contiguous().to(dtype=torch.float32)
    rows = xy.shape[0]
    dev = _wp_device(xy)
    out = torch.empty(rows, dtype=torch.float32, device=xy.device)
    wp.launch(
        _com_stability_margin_kernel,
        dim=rows,
        inputs=[
            wp.from_torch(xy),
            wp.from_torch(vxy),
            wp.from_torch(z),
            float(plateau_radius),
            float(gravity),
            wp.from_torch(out),
        ],
        device=dev,
    )
    return out


def compute_contact_impulse_heatmap(
    pos_xy: torch.Tensor,
    impulse: torch.Tensor,
    max_radius: float = 6.0,
    radial_bins: int = 8,
    angular_bins: int = 16,
) -> torch.Tensor:
    """Accumulate contact impulses into a polar (radial_bins x angular_bins) arena heatmap."""
    ensure_warp()
    xy = pos_xy.contiguous().to(dtype=torch.float32)
    imp = impulse.contiguous().to(dtype=torch.float32)
    dev = _wp_device(xy)
    grid = torch.zeros((radial_bins, angular_bins), dtype=torch.float32, device=xy.device)
    if xy.shape[0] == 0:
        return grid
    wp.launch(
        _contact_heatmap_kernel,
        dim=xy.shape[0],
        inputs=[
            wp.from_torch(xy),
            wp.from_torch(imp),
            float(max_radius),
            int(radial_bins),
            int(angular_bins),
            wp.from_torch(grid),
        ],
        device=dev,
    )
    return grid


def mjwarp_version_info() -> dict[str, str]:
    """Return installed mujoco, mujoco-warp, and warp versions."""
    import mujoco
    import mujoco_warp as mjw

    return {
        "mujoco": getattr(mujoco, "__version__", "unknown"),
        "mujoco_warp": getattr(mjw, "__version__", "unknown"),
        "warp": getattr(wp, "__version__", "unknown"),
        "pi_check": f"{math.pi:.4f}",
    }
