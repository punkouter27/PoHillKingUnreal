#pragma once

// The brain loader (UNITE R14, R41, R46; PRD rules 1-3). It REFUSES and never degrades. These are never loaded, and
// nothing is reshaped to make a brain fit:
//   - a sidecar that does not match the contract and the lock;
//   - a brain built for another contract major;
//   - an .onnx whose bytes changed after its sidecar was written;
//   - a foreign brain that has not earned `portable`;
//   - a development brain outside TEST mode.
// Verify() needs only files and JSON, so the refusal tests run headless (HillTests.cpp).

#include "CoreMinimal.h"
#include "HillContract.gen.h"
#include <atomic>

namespace UE::NNE { class IModelInstanceCPU; }

/** What /diag shows about the loaded (or refused) brain. */
struct POHILLKINGUNREAL_API FHillBrainStatus
{
	FString Path;
	FString Name;
	FString Tier = TEXT("?");
	FString Skill = TEXT("?");
	FString PolicySha;
	/** The skill's command ranges from the card (vx, vy, wz: lo, hi); the coach never commands outside them. */
	float CmdLo[3] = { 0.f, 0.f, 0.f };
	float CmdHi[3] = { 0.f, 0.f, 0.f };
	bool bHasCmdRanges = false;
	bool bLoaded = false;
	bool bOwn = false;			// listed (by policy_sha256, app PoHillKingUnreal) in agents/registry.json
	bool bPortable = false;		// sidecar "portable"
	bool bRobotReady = false;	// sidecar "robot_ready"
	bool bReleaseGrade = false;	// card tier release or robot
	bool bTestOnly = false;		// loaded only because TEST mode allows a development brain (PRD rule 3: no Elo)
	int32 ContractMajor = 0;
	TArray<FString> NotPortableReasons;
	TArray<FString> Problems;	// why it was refused (empty when it may load)
	FString SidecarInterface, SidecarMorphology, SidecarPhysics;

	FString Summary() const;
};

/** The pinned hashes this build runs against: the generated header, cross-checked against contracts.lock.json. */
struct POHILLKINGUNREAL_API FHillLock
{
	FString Interface, Morphology, Physics, MuJoCo;
	int32 ContractMajor = 0;
	bool bMatchesHeader = false;
	FString Error;

	static FHillLock Load(const FString& LockPath = FString());
};

class POHILLKINGUNREAL_API FHillPolicy
{
public:
	/** The R14 / R41 / R46 / TEST-gate checks only (no inference). Fills Out.Problems; true when the brain may load. */
	static bool Verify(const FString& OnnxPath, const FHillLock& Lock, const FString& RegistryPath, bool bTestMode,
		FHillBrainStatus& Out);

	/** Verify, then create the NNE ORT-CPU instance and fix the tensor shapes. Allocates here, never in Run. */
	bool Load(const FString& OnnxPath, const FHillLock& Lock, const FString& RegistryPath, bool bTestMode);
	void Unload();

	/** One observation (131 floats) in, one action (28 floats) out. No allocation. Non-finite outputs are zeroed. */
	bool Run(const float* Obs, float* Action) const;

	bool IsLoaded() const { return Net.IsValid(); }
	const FHillBrainStatus& GetStatus() const { return Status; }

	static FString DefaultRegistryPath();
	static FString SidecarPathFor(const FString& OnnxPath);
	static FString CardPathFor(const FString& OnnxPath);

	mutable std::atomic<uint64> InferenceCycles{ 0 };
	mutable std::atomic<int32> InferenceCalls{ 0 };
	mutable std::atomic<int32> NonFinite{ 0 };

private:
	TSharedPtr<UE::NNE::IModelInstanceCPU> Net;
	FHillBrainStatus Status;
};
