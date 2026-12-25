using UnrealBuildTool;

public class SpeedSeatFlightEditor : ModuleRules
{
	public SpeedSeatFlightEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "UnrealEd", "Landscape", "SpeedSeatFlight"
		});
	}
}
