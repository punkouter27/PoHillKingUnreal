// Automation tests for the pure units (headless: -nullrhi -ExecCmds="Automation RunTests Hill; Quit").
//   Hill.Convert.RoundTrip   R32: one MuJoCo <-> UE conversion, round trip exact
//   Hill.Sha256.Vectors      the FIPS 180-4 vectors (the brain gate trusts this hash)
//   Hill.RoleObs.Golden      R8: the C++ 131-float builder reproduces UNITE's golden_role_obs.npz to 1e-5
//   Hill.Policy.Gate         R14/R41/R46 + PRD rule 3: what loads, what is refused, and why

#include "HillConvert.h"
#include "HillPolicy.h"
#include "HillRoleObs.h"
#include "HillSha256.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	constexpr EAutomationTestFlags HillFlags = EAutomationTestFlags::EngineFilter | EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext;

	TSharedPtr<FJsonObject> ReadJsonFile(const FString& Path)
	{
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *Path)) return nullptr;
		TSharedPtr<FJsonObject> O;
		return FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), O) ? O : nullptr;
	}

	void WriteJsonFile(const FString& Path, const TSharedRef<FJsonObject>& O)
	{
		FString Text;
		FJsonSerializer::Serialize(O, TJsonWriterFactory<>::Create(&Text));
		FFileHelper::SaveStringToFile(Text, *Path);
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FHillConvertRoundTrip, "Hill.Convert.RoundTrip", HillFlags)
bool FHillConvertRoundTrip::RunTest(const FString&)
{
	const double P[3] = { 1.25, -0.5, 0.7332 };
	double Q[4] = { 0.9, 0.1, -0.3, 0.2 };
	const double N = FMath::Sqrt(Q[0] * Q[0] + Q[1] * Q[1] + Q[2] * Q[2] + Q[3] * Q[3]);
	for (double& V : Q) V /= N;
	const FTransform T = HillConvert::ToUE(P, Q);
	TestEqual(TEXT("x -> 100x"), T.GetLocation().X, 125.0);
	TestEqual(TEXT("y -> -100y"), T.GetLocation().Y, 50.0);
	double P2[3], Q2[4];
	HillConvert::PosToMj(T.GetLocation(), P2);
	HillConvert::QuatToMj(T.GetRotation(), Q2);
	for (int32 i = 0; i < 3; ++i) TestTrue(TEXT("position round trip"), FMath::Abs(P2[i] - P[i]) < 1e-9);
	for (int32 i = 0; i < 4; ++i) TestTrue(TEXT("quaternion round trip"), FMath::Abs(Q2[i] - Q[i]) < 1e-9);
	// a MuJoCo +90 deg yaw (turning left, toward +y) is a UE rotation toward -Y
	const double Yaw[4] = { FMath::Cos(UE_DOUBLE_PI / 4), 0.0, 0.0, FMath::Sin(UE_DOUBLE_PI / 4) };	// UE's PI is a float
	const FVector Fwd = HillConvert::QuatToUE(Yaw).RotateVector(FVector::ForwardVector);
	TestTrue(TEXT("mujoco +y is UE -Y"), Fwd.Equals(FVector(0, -1, 0), 1e-12));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FHillSha256Vectors, "Hill.Sha256.Vectors", HillFlags)
bool FHillSha256Vectors::RunTest(const FString&)
{
	const auto Of = [](const char* S) { return HillSha256::Hex((const uint8*)S, (int64)FCStringAnsi::Strlen(S)); };
	TestEqual(TEXT("empty"), Of(""), FString(TEXT("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")));
	TestEqual(TEXT("abc"), Of("abc"), FString(TEXT("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")));
	TestEqual(TEXT("two blocks"), Of("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"),
		FString(TEXT("248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1")));
	TArray<uint8> Million;
	Million.Init((uint8)'a', 1000000);
	TestEqual(TEXT("a x 1e6"), HillSha256::Hex(Million), FString(TEXT("cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FHillRoleObsGolden, "Hill.RoleObs.Golden", HillFlags)
bool FHillRoleObsGolden::RunTest(const FString&)
{
	using namespace HillContract;
	const FString Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("PoHillKing"), TEXT("golden_unitree_r1_a5.json"));
	const TSharedPtr<FJsonObject> G = ReadJsonFile(Path);
	if (!TestTrue(TEXT("golden exported (uv run ... tools/golden_export.py)"), G.IsValid())) return false;
	TestEqual(TEXT("golden interface is the pinned one"), G->GetStringField(TEXT("interface_sha256_16")), FString(InterfaceSha16));
	const double Tol = G->GetNumberField(TEXT("tolerance"));
	const TArray<TSharedPtr<FJsonValue>>& Samples = G->GetArrayField(TEXT("samples"));
	TestEqual(TEXT("100 golden states"), Samples.Num(), 100);
	double Worst = 0.0;
	for (const TSharedPtr<FJsonValue>& SV : Samples)
	{
		const TSharedPtr<FJsonObject> S = SV->AsObject();
		double Pos[NRoles] = {}, Vel[NRoles] = {}, Quat[4], AngVel[3], Phase = S->GetNumberField(TEXT("gait_phase"));
		float Prev[NRoles] = {}, Cmd[3], Obs[NObs];
		const TSharedPtr<FJsonObject> JP = S->GetObjectField(TEXT("joint_pos"));
		const TSharedPtr<FJsonObject> JV = S->GetObjectField(TEXT("joint_vel"));
		for (int32 i = 0; i < NRoles; ++i)
		{
			if (!Joint[i]) continue;
			JP->TryGetNumberField(Joint[i], Pos[i]);
			JV->TryGetNumberField(Joint[i], Vel[i]);
		}
		const auto Arr = [&S](const TCHAR* K) -> const TArray<TSharedPtr<FJsonValue>>& { return S->GetArrayField(K); };
		for (int32 k = 0; k < 4; ++k) Quat[k] = Arr(TEXT("pelvis_quat"))[k]->AsNumber();
		for (int32 k = 0; k < 3; ++k) AngVel[k] = Arr(TEXT("pelvis_angvel"))[k]->AsNumber();
		for (int32 k = 0; k < 3; ++k) Cmd[k] = (float)Arr(TEXT("command"))[k]->AsNumber();
		for (int32 i = 0; i < NRoles; ++i) Prev[i] = (float)Arr(TEXT("prev_action"))[i]->AsNumber();
		HillRoleObs::Build(Pos, Vel, Quat, AngVel, Prev, Cmd, Phase, Obs);
		const TArray<TSharedPtr<FJsonValue>>& Want = Arr(TEXT("obs"));
		for (int32 i = 0; i < NObs; ++i) Worst = FMath::Max(Worst, FMath::Abs((double)Obs[i] - Want[i]->AsNumber()));
	}
	AddInfo(FString::Printf(TEXT("max |obs - golden| = %.3g over %d states (tolerance %.0e)"), Worst, Samples.Num(), Tol));
	TestTrue(TEXT("C++ obs reproduces the UNITE golden"), Worst <= Tol);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FHillPolicyGate, "Hill.Policy.Gate", HillFlags)
bool FHillPolicyGate::RunTest(const FString&)
{
	using namespace HillContract;
	const FHillLock Lock = FHillLock::Load();
	if (!TestTrue(TEXT("lock matches the generated header"), Lock.bMatchesHeader)) return false;

	const FString Dir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("PoHillKing"), TEXT("gate_fixtures"));
	IFileManager::Get().DeleteDirectory(*Dir, false, true);
	IFileManager::Get().MakeDirectory(*Dir, true);
	const FString Registry = FPaths::Combine(Dir, TEXT("registry.json"));

	// A fixture brain: Verify never runs inference, so the .onnx bytes only need a matching policy_sha256.
	const auto MakeBrain = [&](const FString& Name, const FString& Tier, bool bPortable, int32 Major, const FString& Interface)
	{
		const FString Onnx = FPaths::Combine(Dir, Name + TEXT(".onnx"));
		FFileHelper::SaveStringToFile(TEXT("fixture brain ") + Name, *Onnx);
		const TSharedRef<FJsonObject> Card = MakeShared<FJsonObject>();
		Card->SetStringField(TEXT("tier"), Tier);
		const TSharedRef<FJsonObject> Skill = MakeShared<FJsonObject>();
		Skill->SetStringField(TEXT("name"), TEXT("walk"));
		const TSharedRef<FJsonObject> Ranges = MakeShared<FJsonObject>();
		const auto Pair = [](double A, double B) { return TArray<TSharedPtr<FJsonValue>>{ MakeShared<FJsonValueNumber>(A), MakeShared<FJsonValueNumber>(B) }; };
		Ranges->SetArrayField(TEXT("vx"), Pair(-0.4, 0.8));
		Ranges->SetArrayField(TEXT("vy"), Pair(-0.3, 0.3));
		Ranges->SetArrayField(TEXT("wz"), Pair(-0.5, 0.5));
		Skill->SetObjectField(TEXT("command_ranges"), Ranges);
		Card->SetObjectField(TEXT("skill"), Skill);
		WriteJsonFile(FHillPolicy::CardPathFor(Onnx), Card);
		const TSharedRef<FJsonObject> Sc = MakeShared<FJsonObject>();
		Sc->SetStringField(TEXT("creature"), Creature);
		Sc->SetNumberField(TEXT("contract_version"), Major);
		Sc->SetStringField(TEXT("interface_sha256"), Interface);
		Sc->SetStringField(TEXT("morphology_sha256"), MorphologySha256);
		Sc->SetStringField(TEXT("physics_sha256"), PhysicsSha256);
		Sc->SetNumberField(TEXT("n_obs"), NObs);
		Sc->SetNumberField(TEXT("n_action"), NAction);
		Sc->SetStringField(TEXT("mujoco"), MuJoCoVersion);
		Sc->SetStringField(TEXT("policy_sha256"), HillSha256::HexFile(Onnx));
		Sc->SetStringField(TEXT("training_card_sha256"), HillSha256::HexFile(FHillPolicy::CardPathFor(Onnx)));
		Sc->SetBoolField(TEXT("portable"), bPortable);
		WriteJsonFile(FHillPolicy::SidecarPathFor(Onnx), Sc);
		return Onnx;
	};

	const FString Release = MakeBrain(TEXT("walk_release"), TEXT("release"), true, ContractMajor, InterfaceSha256);
	const FString Dev = MakeBrain(TEXT("walk_dev"), TEXT("dev"), false, ContractMajor, InterfaceSha256);
	const FString OldMajor = MakeBrain(TEXT("walk_v2"), TEXT("release"), true, 2, InterfaceSha256);
	const FString OtherIface = MakeBrain(TEXT("walk_other"), TEXT("release"), true, ContractMajor,
		TEXT("94377ebae772ff6ce29d36bfbd90a71c86ffaba5cbc88a2639ac0bf3332650e9"));
	const FString Tampered = MakeBrain(TEXT("walk_tampered"), TEXT("release"), true, ContractMajor, InterfaceSha256);
	FFileHelper::SaveStringToFile(TEXT("one byte changed"), *Tampered);

	FHillBrainStatus S;
	TestTrue(TEXT("release portable brain loads in play"), FHillPolicy::Verify(Release, Lock, Registry, false, S));
	TestTrue(TEXT("... and is release grade, not test-only"), S.bReleaseGrade && !S.bTestOnly && S.bHasCmdRanges);
	TestEqual(TEXT("... with the card's vx range"), S.CmdHi[0], 0.8f);

	TestFalse(TEXT("dev brain refused in play"), FHillPolicy::Verify(Dev, Lock, Registry, false, S));
	TestTrue(TEXT("dev brain loads in TEST mode"), FHillPolicy::Verify(Dev, Lock, Registry, true, S));
	TestTrue(TEXT("... flagged test-only (no Elo)"), S.bTestOnly);

	TestFalse(TEXT("v2 brain refused even in TEST"), FHillPolicy::Verify(OldMajor, Lock, Registry, true, S));
	TestTrue(TEXT("... with the R46 reason"), S.Problems.Num() > 0 && S.Problems[0].Contains(TEXT("UNITE v2")));
	TestFalse(TEXT("other interface refused even in TEST"), FHillPolicy::Verify(OtherIface, Lock, Registry, true, S));
	TestFalse(TEXT("changed .onnx refused even in TEST"), FHillPolicy::Verify(Tampered, Lock, Registry, true, S));
	TestTrue(TEXT("... with the policy_sha256 reason"),
		S.Problems.ContainsByPredicate([](const FString& P) { return P.Contains(TEXT("policy_sha256")); }));
	return true;
}

#endif
