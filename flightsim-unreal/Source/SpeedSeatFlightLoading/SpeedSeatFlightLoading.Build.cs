using UnrealBuildTool;

public class SpeedSeatFlightLoading : ModuleRules
{
	public SpeedSeatFlightLoading(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "MoviePlayer", "Slate", "SlateCore", "ImageCore", "ImageWrapper" });
	}
}
