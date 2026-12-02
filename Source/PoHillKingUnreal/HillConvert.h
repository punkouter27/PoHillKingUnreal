#pragma once

// The ONE MuJoCo <-> Unreal conversion (UNITE RULES.md R32, UNREAL-HUMANOID.md §5). Nothing else in this module converts
// coordinates, and no caller adds its own fix-up.
//   MuJoCo: right-handed, Z-up, metres, quaternion (w, x, y, z).
//   Unreal: left-handed, Z-up, centimetres, FQuat(X, Y, Z, W).
//   position (x, y, z)    -> (100 x, -100 y, 100 z)
//   rotation (w, x, y, z) -> (w, -x, y, -z)
// Covered by Hill.Convert.RoundTrip (HillTests.cpp).

#include "CoreMinimal.h"

namespace HillConvert
{
	inline constexpr double MetresToCm = 100.0;

	inline FVector PosToUE(const double* P) { return FVector(MetresToCm * P[0], -MetresToCm * P[1], MetresToCm * P[2]); }
	inline FQuat QuatToUE(const double* Q) { return FQuat(-Q[1], Q[2], -Q[3], Q[0]); }
	inline FTransform ToUE(const double* P, const double* Q) { return FTransform(QuatToUE(Q), PosToUE(P)); }

	inline void PosToMj(const FVector& V, double* Out) { Out[0] = V.X / MetresToCm; Out[1] = -V.Y / MetresToCm; Out[2] = V.Z / MetresToCm; }
	inline void QuatToMj(const FQuat& Q, double* Out) { Out[0] = Q.W; Out[1] = -Q.X; Out[2] = Q.Y; Out[3] = -Q.Z; }

	/** A MuJoCo-frame direction (velocity, force) into Unreal axes, without the cm scale. */
	inline FVector DirToUE(const double* V) { return FVector(V[0], -V[1], V[2]); }
	inline void DirToMj(const FVector& V, double* Out) { Out[0] = V.X; Out[1] = -V.Y; Out[2] = V.Z; }
}
