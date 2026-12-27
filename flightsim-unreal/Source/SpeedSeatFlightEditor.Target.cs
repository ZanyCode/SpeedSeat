using UnrealBuildTool;

public class SpeedSeatFlightEditorTarget : TargetRules
{
	public SpeedSeatFlightEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new string[] { "SpeedSeatFlight", "SpeedSeatFlightLoading", "SpeedSeatFlightEditor" });
	}
}
