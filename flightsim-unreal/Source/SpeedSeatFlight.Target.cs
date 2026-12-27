using UnrealBuildTool;

public class SpeedSeatFlightTarget : TargetRules
{
	public SpeedSeatFlightTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new string[] { "SpeedSeatFlight", "SpeedSeatFlightLoading" });
	}
}
