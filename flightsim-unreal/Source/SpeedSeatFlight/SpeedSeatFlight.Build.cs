using UnrealBuildTool;

public class SpeedSeatFlight : ModuleRules
{
	public SpeedSeatFlight(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;   // file-local names (Sr, Pen) clash when files are merged, depending on which ones git reports as changed

		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "ApplicationCore", "Engine", "InputCore", "Json", "Sockets", "Networking",
			"Slate", "SlateCore", "UMG", "RenderCore", "RHI", "ImageWrapper", "AudioMixer", "AudioExtensions", "ProceduralMeshComponent", "MeshDescription", "StaticMeshDescription", "Landscape"
		});

		if (Target.Platform == UnrealTargetPlatform.Win64)
		{
			// Steering wheels (Thrustmaster T150 etc.) are DirectInput devices; UE only reads XInput.
			PublicSystemLibraries.AddRange(new string[] { "dinput8.lib", "dxguid.lib" });
		}
	}
}
