#pragma once

// The native 131-float observation builder (UNITE R6/R8), written from the contract's slot rules (HillContract.gen.h).
// It is this repo's own implementation. The evidence that it is right is that it reproduces UNITE's
// golden_role_obs.npz to 1e-5 (Hill.RoleObs.Golden). It allocates nothing.

#include "CoreMinimal.h"
#include "HillContract.gen.h"

namespace HillRoleObs
{
	/**
	 * Build one observation.
	 * JointPos / JointVel: raw q and qd per ROLE (contract canonical order); masked roles are ignored (they stay 0).
	 * PelvisQuat: (w, x, y, z) MuJoCo. PelvisAngVel: free-joint angular velocity (body frame).
	 * PrevAction: the raw policy output of the previous step, in role order (0 after reset).
	 * Cmd: vx, vy (m/s), wz (rad/s). GaitPhase: p in [0, 1); the [sin, cos] pair is zero while |Cmd| < 0.1.
	 */
	POHILLKINGUNREAL_API void Build(const double JointPos[HillContract::NRoles], const double JointVel[HillContract::NRoles],
		const double PelvisQuat[4], const double PelvisAngVel[3], const float PrevAction[HillContract::NRoles],
		const float Cmd[3], double GaitPhase, float Out[HillContract::NObs]);

	/** World down (0, 0, -1) in the body frame: R^T g, with MuJoCo's quaternion-to-matrix rule. */
	POHILLKINGUNREAL_API void ProjectedGravity(const double Quat[4], double Out[3]);
}
