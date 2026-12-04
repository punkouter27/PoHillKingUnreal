#include "HillPolicy.h"

#include "Dom/JsonObject.h"
#include "HillSha256.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NNE.h"
#include "NNEModelData.h"
#include "NNERuntimeCPU.h"
#include "PoHillKingUnreal.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/Package.h"
#include <cmath>

namespace
{
	TSharedPtr<FJsonObject> ReadJson(const FString& Path)
	{
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *Path)) return nullptr;
		TSharedPtr<FJsonObject> O;
		const TSharedRef<TJsonReader<>> R = TJsonReaderFactory<>::Create(Text);
		return FJsonSerializer::Deserialize(R, O) ? O : nullptr;
	}

	FString Str(const FJsonObject& O, const TCHAR* K)
	{
		FString V;
		return O.TryGetStringField(K, V) ? V : FString();
	}

	FString Short(const FString& S) { return S.Left(16); }

	bool IsReleaseTier(const FString& Tier) { return Tier == TEXT("release") || Tier == TEXT("robot"); }
}

FString FHillBrainStatus::Summary() const
{
	if (!bLoaded)
		return FString::Printf(TEXT("brain incompatible: %s (%s)"), *Name, Problems.Num() ? *Problems[0] : TEXT("not loaded"));
	return FString::Printf(TEXT("%s (%s): tier %s, %s, %s%s"), *Name, *Skill, *Tier, bOwn ? TEXT("own") : TEXT("foreign"),
		bPortable ? TEXT("PORTABLE") : TEXT("NOT PORTABLE"), bTestOnly ? TEXT(", TEST ONLY") : TEXT(""));
}

FHillLock FHillLock::Load(const FString& LockPath)
{
	FHillLock L;
	const FString Path = LockPath.IsEmpty() ? FPaths::Combine(FPaths::ProjectDir(), TEXT("contracts.lock.json")) : LockPath;
	const TSharedPtr<FJsonObject> J = ReadJson(Path);
	const TArray<TSharedPtr<FJsonValue>>* Creatures = nullptr;
	if (!J || !J->TryGetArrayField(TEXT("creatures"), Creatures))
	{
		L.Error = FString::Printf(TEXT("cannot read %s"), *Path);
		return L;
	}
	J->TryGetNumberField(TEXT("contract_version"), L.ContractMajor);
	for (const TSharedPtr<FJsonValue>& V : *Creatures)
	{
		const TSharedPtr<FJsonObject> E = V->AsObject();
		if (!E.IsValid() || Str(*E, TEXT("id")) != HillContract::Creature) continue;
		if (L.ContractMajor == 0) E->TryGetNumberField(TEXT("contract_version"), L.ContractMajor);
		const TSharedPtr<FJsonObject>* H = nullptr;
		const FJsonObject& Hashes = (E->TryGetObjectField(TEXT("hashes"), H) && H && (*H).IsValid()) ? **H : *E;
		L.Interface = Str(Hashes, TEXT("interface_sha256"));
		L.Morphology = Str(Hashes, TEXT("morphology_sha256"));
		L.Physics = Str(Hashes, TEXT("physics_sha256"));
		L.MuJoCo = Str(*E, TEXT("mujoco"));
	}
	L.bMatchesHeader = L.Interface == HillContract::InterfaceSha256 && L.Morphology == HillContract::MorphologySha256
		&& L.Physics == HillContract::PhysicsSha256 && L.MuJoCo == HillContract::MuJoCoVersion
		&& L.ContractMajor == HillContract::ContractMajor;
	if (!L.bMatchesHeader)
		L.Error = TEXT("contracts.lock.json and HillContract.gen.h disagree: run tools/contract.py --header (this build is stale)");
	return L;
}

FString FHillPolicy::DefaultRegistryPath() { return FPaths::Combine(FPaths::ProjectDir(), TEXT("agents/registry.json")); }
FString FHillPolicy::SidecarPathFor(const FString& OnnxPath) { return FPaths::ChangeExtension(OnnxPath, TEXT("json")); }
FString FHillPolicy::CardPathFor(const FString& OnnxPath) { return FPaths::ChangeExtension(OnnxPath, TEXT("")) + TEXT(".training.json"); }

bool FHillPolicy::Verify(const FString& OnnxPath, const FHillLock& Lock, const FString& RegistryPath, bool bTestMode,
	FHillBrainStatus& Out)
{
	Out = FHillBrainStatus();
	Out.Path = OnnxPath;
	Out.Name = FPaths::GetBaseFilename(OnnxPath);
	TArray<FString>& P = Out.Problems;

	if (!Lock.bMatchesHeader) P.Add(Lock.Error);
	if (!FPaths::FileExists(OnnxPath)) { P.Add(TEXT("no .onnx at that path")); return false; }
	const TSharedPtr<FJsonObject> Sc = ReadJson(SidecarPathFor(OnnxPath));
	if (!Sc) { P.Add(TEXT("no sidecar beside the .onnx (R10)")); return false; }

	Out.SidecarInterface = Str(*Sc, TEXT("interface_sha256"));
	Out.SidecarMorphology = Str(*Sc, TEXT("morphology_sha256"));
	Out.SidecarPhysics = Str(*Sc, TEXT("physics_sha256"));
	Sc->TryGetBoolField(TEXT("portable"), Out.bPortable);
	Sc->TryGetBoolField(TEXT("robot_ready"), Out.bRobotReady);
	Out.ContractMajor = 1;	// UNITE R46: a sidecar without contract_version is a v1 brain
	Sc->TryGetNumberField(TEXT("contract_version"), Out.ContractMajor);
	const TArray<TSharedPtr<FJsonValue>>* Reasons = nullptr;
	if (Sc->TryGetArrayField(TEXT("not_portable_reasons"), Reasons))
		for (const TSharedPtr<FJsonValue>& R : *Reasons) Out.NotPortableReasons.Add(R->AsString());

	if (Str(*Sc, TEXT("creature")) != HillContract::Creature)
		P.Add(FString::Printf(TEXT("sidecar creature '%s' is not %s"), *Str(*Sc, TEXT("creature")), HillContract::Creature));
	if (Out.ContractMajor != HillContract::ContractMajor)
		P.Add(FString::Printf(TEXT("brain is UNITE v%d, this game is v%d (R46: retrain, never re-export)"), Out.ContractMajor,
			HillContract::ContractMajor));
	struct FHashRow { const TCHAR* Key; FString Got; FString Locked; FString Header; };
	const FHashRow Hashes[] = {
		{ TEXT("interface_sha256"), Out.SidecarInterface, Lock.Interface, HillContract::InterfaceSha256 },
		{ TEXT("morphology_sha256"), Out.SidecarMorphology, Lock.Morphology, HillContract::MorphologySha256 },
		{ TEXT("physics_sha256"), Out.SidecarPhysics, Lock.Physics, HillContract::PhysicsSha256 } };
	for (const FHashRow& H : Hashes)
		if (H.Got != H.Locked || H.Got != H.Header)
			P.Add(FString::Printf(TEXT("%s: sidecar %s, lock %s, contract %s"), H.Key, *Short(H.Got), *Short(H.Locked), *Short(H.Header)));
	int32 NObs = -1, NAct = -1;
	Sc->TryGetNumberField(TEXT("n_obs"), NObs);
	Sc->TryGetNumberField(TEXT("n_action"), NAct);
	if (NObs != HillContract::NObs || NAct != HillContract::NAction)
		P.Add(FString::Printf(TEXT("sidecar shape %d -> %d, contract %d -> %d"), NObs, NAct, HillContract::NObs, HillContract::NAction));
	if (Str(*Sc, TEXT("mujoco")) != HillContract::MuJoCoVersion)
		P.Add(FString::Printf(TEXT("sidecar mujoco %s != %s (R17)"), *Str(*Sc, TEXT("mujoco")), HillContract::MuJoCoVersion));

	Out.PolicySha = HillSha256::HexFile(OnnxPath);
	if (Str(*Sc, TEXT("policy_sha256")) != Out.PolicySha)
		P.Add(FString::Printf(TEXT("policy_sha256: sidecar %s, file %s (the .onnx changed after its sidecar was written)"),
			*Short(Str(*Sc, TEXT("policy_sha256"))), *Short(Out.PolicySha)));
	const FString CardSha = Str(*Sc, TEXT("training_card_sha256"));
	if (!CardSha.IsEmpty() && HillSha256::HexFile(CardPathFor(OnnxPath)) != CardSha)
		P.Add(TEXT("training card changed or missing since the sidecar was written"));

	if (const TSharedPtr<FJsonObject> Card = ReadJson(CardPathFor(OnnxPath)))
	{
		Out.Tier = Str(*Card, TEXT("tier"));
		const TSharedPtr<FJsonObject>* SkillObj = nullptr;
		const TSharedPtr<FJsonObject>* Ranges = nullptr;
		if (Card->TryGetObjectField(TEXT("skill"), SkillObj))
		{
			Out.Skill = Str(**SkillObj, TEXT("name"));
			if ((*SkillObj)->TryGetObjectField(TEXT("command_ranges"), Ranges))
			{
				const TCHAR* Keys[3] = { TEXT("vx"), TEXT("vy"), TEXT("wz") };
				int32 Got = 0;
				for (int32 k = 0; k < 3; ++k)
				{
					const TArray<TSharedPtr<FJsonValue>>* R = nullptr;
					if ((*Ranges)->TryGetArrayField(Keys[k], R) && R->Num() == 2)
					{
						Out.CmdLo[k] = (float)(*R)[0]->AsNumber();
						Out.CmdHi[k] = (float)(*R)[1]->AsNumber();
						++Got;
					}
				}
				Out.bHasCmdRanges = Got == 3;
			}
		}
	}
	else Out.Tier = TEXT("none");
	Out.bReleaseGrade = IsReleaseTier(Out.Tier);

	// own or foreign (R41): own means this repo's registry lists exactly these bytes for this app
	if (const TSharedPtr<FJsonObject> Reg = ReadJson(RegistryPath))
	{
		const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
		if (Reg->TryGetArrayField(TEXT("policies"), Rows))
			for (const TSharedPtr<FJsonValue>& A : *Rows)
			{
				const TSharedPtr<FJsonObject> O = A->AsObject();
				if (O.IsValid() && Str(*O, TEXT("policy_sha256")) == Out.PolicySha && Str(*O, TEXT("app")) == TEXT("PoHillKingUnreal"))
					Out.bOwn = true;
			}
	}
	// PRD rule 3: normal play runs only release-grade portable brains; TEST mode may run a development brain
	if (!Out.bReleaseGrade || !Out.bPortable)
	{
		if (bTestMode) Out.bTestOnly = true;
		else
		{
			const FString Why = Out.NotPortableReasons.Num() ? FString::Join(Out.NotPortableReasons, TEXT("; "))
				: FString::Printf(TEXT("tier %s"), *Out.Tier);
			P.Add(FString::Printf(TEXT("not a release-grade portable brain (R41, PRD rule 3): %s; run with -HillTest to try it"), *Why));
		}
	}
	return P.Num() == 0;
}

bool FHillPolicy::Load(const FString& OnnxPath, const FHillLock& Lock, const FString& RegistryPath, bool bTestMode)
{
	Unload();
	if (!Verify(OnnxPath, Lock, RegistryPath, bTestMode, Status))
	{
		UE_LOG(LogHill, Error, TEXT("brain incompatible, refused %s: %s"), *OnnxPath, *FString::Join(Status.Problems, TEXT("; ")));
		return false;
	}
	TArray<uint8> Bytes;
	FFileHelper::LoadFileToArray(Bytes, *OnnxPath);
	UNNEModelData* Data = NewObject<UNNEModelData>(GetTransientPackage(), FName(*Status.Name));
	Data->AddToRoot();
	Data->Init(TEXT("onnx"), Bytes);
	const TWeakInterfacePtr<INNERuntimeCPU> Runtime = UE::NNE::GetRuntime<INNERuntimeCPU>(TEXT("NNERuntimeORTCpu"));
	TSharedPtr<UE::NNE::IModelCPU> Model = Runtime.IsValid() ? Runtime->CreateModelCPU(Data) : nullptr;
	Net = Model ? Model->CreateModelInstanceCPU() : nullptr;
	Data->RemoveFromRoot();
	if (!Net)
	{
		Status.Problems.Add(TEXT("NNERuntimeORTCpu could not create the model"));
		return false;
	}
	const TConstArrayView<UE::NNE::FTensorDesc> In = Net->GetInputTensorDescs();
	const TConstArrayView<UE::NNE::FTensorDesc> OutD = Net->GetOutputTensorDescs();
	const uint32 Shape[] = { 1, (uint32)HillContract::NObs };
	const bool bShapes = In.Num() == 1 && OutD.Num() == 1
		&& Net->SetInputTensorShapes({ UE::NNE::FTensorShape::Make(Shape) }) == UE::NNE::EResultStatus::Ok;
	const TConstArrayView<int32> OutShape = bShapes ? OutD[0].GetShape().GetData() : TConstArrayView<int32>();
	if (!bShapes || OutShape.Num() != 2 || (OutShape[1] != HillContract::NAction && OutShape[1] != -1))
	{
		Status.Problems.Add(TEXT("graph is not obs[1,131] -> action[1,28]"));
		Net.Reset();
		return false;
	}
	Status.bLoaded = true;
	UE_LOG(LogHill, Log, TEXT("brain loaded: %s"), *Status.Summary());
	return true;
}

void FHillPolicy::Unload()
{
	Net.Reset();
	Status = FHillBrainStatus();
}

bool FHillPolicy::Run(const float* Obs, float* Action) const
{
	if (!Net) return false;
	const UE::NNE::FTensorBindingCPU In{ (void*)Obs, (uint64)HillContract::NObs * sizeof(float) };
	const UE::NNE::FTensorBindingCPU Out{ Action, (uint64)HillContract::NAction * sizeof(float) };
	const uint64 T0 = FPlatformTime::Cycles64();
	const bool bOk = Net->RunSync({ In }, { Out }) == UE::NNE::EResultStatus::Ok;
	InferenceCycles.fetch_add(FPlatformTime::Cycles64() - T0, std::memory_order_relaxed);
	InferenceCalls.fetch_add(1, std::memory_order_relaxed);
	for (int32 i = 0; i < HillContract::NAction; ++i)
		if (!std::isfinite(Action[i])) { Action[i] = 0.f; NonFinite.fetch_add(1, std::memory_order_relaxed); }
	return bOk;
}
