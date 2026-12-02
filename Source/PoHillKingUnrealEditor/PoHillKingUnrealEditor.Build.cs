using UnrealBuildTool;

// Editor-only helpers for the content scripts (Scripts/*.py) and the editor-context automation tests.
public class PoHillKingUnrealEditor : ModuleRules
{
	public PoHillKingUnrealEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "UnrealEd", "AssetRegistry", "PoHillKingUnreal" });
	}
}
