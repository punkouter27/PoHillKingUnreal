#include "PoHillKingUnreal.h"

#include "HillContract.gen.h"
#include "Modules/ModuleManager.h"
#include "mujoco/mujoco.h"

DEFINE_LOG_CATEGORY(LogHill);

// R17: the MuJoCo this binary links must be the contract's. The header the plugin compiles against is checked here at
// compile time; the DLL actually loaded is checked at startup (a stale third_party/install would pass the first).
static_assert(mjVERSION_HEADER == HillContract::MuJoCoVersionHeader,
	"URLab's MuJoCo header is not the UNITE contract's version: run Scripts/setup_urlab.ps1");

class FPoHillKingUnrealModule : public FDefaultGameModuleImpl
{
public:
	virtual void StartupModule() override
	{
		// mujoco.dll is delay-loaded; URLab's StartupModule is what LoadLibrary()s it from the plugin's install folder,
		// so URLab must be up before the first mj_* call here.
		FModuleManager::Get().LoadModuleChecked(TEXT("URLab"));
		const int Loaded = mj_version();
		UE_LOG(LogHill, Log, TEXT("PoHillKingUnreal %s: MuJoCo %s (mj_version %d), UNITE v%d %s interface %s"),
			TEXT(HILL_BUILD_VERSION), UTF8_TO_TCHAR(mj_versionString()), Loaded, HillContract::ContractMajor,
			HillContract::Creature, HillContract::InterfaceSha16);
		if (Loaded != HillContract::MuJoCoVersionHeader)
		{
			UE_LOG(LogHill, Error, TEXT("MuJoCo DLL is %d, the contract pins %s (R17): brains will be refused"),
				Loaded, HillContract::MuJoCoVersion);
		}
	}
};

IMPLEMENT_PRIMARY_GAME_MODULE(FPoHillKingUnrealModule, PoHillKingUnreal, "PoHillKingUnreal");
