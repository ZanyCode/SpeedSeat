// Bindings: old controls.ini files get the new default keys, own bindings survive, a key belongs to one action.
// Run:  UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecCmds="Automation RunTests SpeedSeat.Flight.Controls;Quit" -unattended -nullrhi

#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "FlightControls.h"
#include "GameFramework/InputSettings.h"
#include "GameFramework/PlayerInput.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FControlsBindingTest, "SpeedSeat.Flight.Controls.Bindings",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FControlsBindingTest::RunTest(const FString&)
{
	const FString File = FPaths::CreateTempFilename(*FPaths::ProjectIntermediateDir(), TEXT("controls_test"), TEXT(".ini"));
	auto Write = [&](const TCHAR* T) { FFileHelper::SaveStringToFile(T, *File); };

	// a file from before F1 existed, with own keys and an own button
	Write(TEXT("[general]\nauto_rudder = off\n[keys]\nflaps_down = G   ; mine\nthrottle_up = LeftShift, Add\ncamera_next = C\nreset = R\n")
		TEXT("[buttons_t150]\ndevice = \"T150|TMX\"\nparking_brake = 3\ncamera_next = 5, 9\n"));
	FFlightControlsInput In;
	In.ConfigFile = File;
	In.Load();
	TestEqual(TEXT("F1 arrives in an old file"), In.KeyText("toggle_legend"), FString(TEXT("F1")));
	TestEqual(TEXT("M arrives in an old file"), In.KeyText("map_toggle"), FString(TEXT("M")));
	TestEqual(TEXT("and its button on the wheel"), In.ButtonText("map_toggle"), FString(TEXT("Knopf 10")));
	TestEqual(TEXT("own key"), In.KeyText("flaps_down"), FString(TEXT("G")));
	TestEqual(TEXT("two keys"), In.KeyText("throttle_up"), FString(TEXT("Shift links / Num +")));
	TestEqual(TEXT("button without a wheel"), In.ButtonText("parking_brake"), FString(TEXT("Knopf 3")));

	// a key moves to the new action, everything else stays
	In.AssignKey("camera_next", EKeys::R);
	TestEqual(TEXT("new key"), In.KeyText("camera_next"), FString(TEXT("R")));
	TestEqual(TEXT("old action lost it"), In.KeyText("reset"), FString());
	In.AssignKey("reset", EKeys::Add);
	TestEqual(TEXT("one of two keys moved"), In.KeyText("throttle_up"), FString(TEXT("Shift links")));
	In.AssignKey("reset", EKeys::F1);
	TestEqual(TEXT("the default does not take a used key back"), In.KeyText("toggle_legend"), FString());
	In.AssignKey("reset", EKeys::F2);
	In.Load();
	TestEqual(TEXT("an action set to none stays empty"), In.KeyText("toggle_legend"), FString());
	TestEqual(TEXT("own key still there"), In.KeyText("flaps_down"), FString(TEXT("G")));

	// the same for buttons
	In.AssignButton("reset", TEXT("Thrustmaster T150 Racing Wheel"), TEXT("5"));
	TestEqual(TEXT("new button"), In.ButtonText("reset"), FString(TEXT("Knopf 5")));
	TestEqual(TEXT("one of two buttons moved"), In.ButtonText("camera_next"), FString(TEXT("Knopf 9")));
	In.AssignButton("reset", TEXT("Thrustmaster T150 Racing Wheel"), TEXT("3"));
	TestEqual(TEXT("the only button moved"), In.ButtonText("parking_brake"), FString());
	In.AssignButton("reset", TEXT("Thrustmaster T150 Racing Wheel"), TEXT("10"));
	In.Load();
	TestEqual(TEXT("the default does not take a used button back"), In.ButtonText("map_toggle"), FString());
	FString Text;
	FFileHelper::LoadFileToString(Text, *File);
	TestTrue(TEXT("other settings untouched"), Text.Contains(TEXT("auto_rudder = off")));

	// a pressed key is bound in the menu, but does not trigger its new action
	const FKey New = EKeys::K;
	bool bDown = false;
	auto Keys = [&](const FKey& K) { return bDown && K == New; };
	In.BeginCapture("camera_next", FFlightControlsInput::ECapture::Key);
	for (int32 i = 0; i < 20; ++i) In.Update(1.f / 60.f, Keys);
	TestTrue(TEXT("still listening"), In.IsCapturing());
	bDown = true;
	bool bFired = false;
	for (int32 i = 0; i < 5; ++i) { In.Update(1.f / 60.f, Keys); bFired |= In.WasPressed("camera_next"); }
	TestFalse(TEXT("done"), In.IsCapturing());
	TestEqual(TEXT("captured"), In.KeyText("camera_next"), FString(TEXT("K")));
	TestFalse(TEXT("does not fire while still held"), bFired);
	bDown = false; In.Update(1.f / 60.f, Keys);
	bDown = true; In.Update(1.f / 60.f, Keys);
	TestTrue(TEXT("fires on the next press"), In.WasPressed("camera_next"));

	// Henry's laptop: pedals the other way round, button 4 used twice. Reported, not changed.
	Write(TEXT("[keys]\nreset = R\n[buttons_t150]\ndevice = \"T150\"\ncamera_next = 4\ntoggle_hud = 4\nreset = 8\n")
		TEXT("[axis_t150_gas]\ntarget = throttle\ndevice = \"T150\"\naxis = 5\n[axis_t150_brake]\ntarget = brake\ndevice = \"T150\"\naxis = 1\n"));
	FString Before, After;
	FFileHelper::LoadFileToString(Before, *File);
	In.Load();
	TestFalse(TEXT("throttle is not called brake pedal"), In.AxisText("throttle").Contains(TEXT("Brems")));
	TestFalse(TEXT("brake is not called throttle pedal"), In.AxisText("brake").Contains(TEXT("Gas")));
	TestNotEqual(TEXT("the pedals have different names"), In.AxisText("throttle"), In.AxisText("brake"));
	const TArray<FFlightControlsInput::FDouble> D = In.DoubleBindings();
	if (TestEqual(TEXT("one double binding"), D.Num(), 1))
	{
		TestEqual(TEXT("its button"), D[0].Name, FString(TEXT("Knopf 4")));
		TestTrue(TEXT("its actions"), D[0].Actions.Num() == 2 && D[0].Actions.Contains("camera_next") && D[0].Actions.Contains("toggle_hud"));
	}
	FFileHelper::LoadFileToString(After, *File);
	TestEqual(TEXT("file untouched"), After, Before);

	// "reset to defaults" and a new PC: pedals and paddles as Henry has them (2026-12-26)
	In.ResetToDefaults();
	FFileHelper::LoadFileToString(After, *File);
	TestTrue(TEXT("defaults written"), After.Contains(TEXT("[buttons_t150]")) && After.Contains(TEXT("[axis_any_roll]")));
	TestTrue(TEXT("gas on Rz"), In.AxisText("throttle").Contains(TEXT("Rz")));
	TestTrue(TEXT("brake on Y"), In.AxisText("brake").Contains(TEXT("Y")));
	TestEqual(TEXT("right paddle = nose up"), In.ButtonText("elevator_up"), FString(TEXT("Wippe rechts")));
	TestEqual(TEXT("left paddle = nose down"), In.ButtonText("elevator_down"), FString(TEXT("Wippe links")));
	TestEqual(TEXT("nothing bound twice"), In.DoubleBindings().Num(), 0);

	IFileManager::Get().Delete(*File);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FControlsEngineKeysTest, "SpeedSeat.Flight.Controls.EngineKeys",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FControlsEngineKeysTest::RunTest(const FString&)
{
	// the engine's F1 = wireframe must be gone from the input class the game uses (Config/DefaultInput.ini)
	const UPlayerInput* In = GetDefault<UPlayerInput>(UInputSettings::GetDefaultPlayerInputClass());
	for (const FKeyBind& B : In->DebugExecBindings)
	{
		AddInfo(FString::Printf(TEXT("engine key %s = %s"), *B.Key.ToString(), *B.Command));
		TestFalse(TEXT("no debug view on a function key"), B.Command.StartsWith(TEXT("viewmode")));
	}
	return true;
}

#endif
