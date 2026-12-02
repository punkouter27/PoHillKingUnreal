using UnrealBuildTool;

public class PoHillKingUnrealEditorTarget : TargetRules
{
	public PoHillKingUnrealEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V7;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
		ExtraModuleNames.Add("PoHillKingUnreal");
		ExtraModuleNames.Add("PoHillKingUnrealEditor");
	}
}
