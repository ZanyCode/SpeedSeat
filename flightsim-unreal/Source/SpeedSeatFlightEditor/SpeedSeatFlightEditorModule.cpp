#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "Misc/App.h"
#include "Misc/MessageDialog.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogSpeedSeatAssets, Log, All);

/** Opened without its assets (Git LFS), the project shows an empty world and packages a broken game without saying why.
 *  The same check as before every compile, tools/assets/verify.ps1, for starts of the editor that compile nothing. */
class FSpeedSeatFlightEditorModule : public FDefaultModuleImpl
{
	virtual void StartupModule() override
	{
		const FString Script = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../tools/assets/verify.ps1"));
		int32 Code = -1;
		FString Report, Errors;
		if (!FPlatformProcess::ExecProcess(TEXT("powershell.exe"), *FString::Printf(TEXT("-NoProfile -ExecutionPolicy Bypass -File \"%s\""), *Script), &Code, &Report, &Errors))
		{
			Code = -1;
		}
		if (Code == 0) return;
		if (Report.IsEmpty()) Report = FString::Printf(TEXT("The asset check %s could not run (code %d). %s"), *Script, Code, *Errors);
		UE_LOG(LogSpeedSeatAssets, Error, TEXT("%s"), *Report);
		if (IsRunningCommandlet() || FApp::IsUnattended())
		{
			// packaging, tests, level build: stop here instead of going on with half the assets
			FPlatformMisc::RequestExitWithStatus(true, 1);
		}
		else if (FMessageDialog::Open(EAppMsgCategory::Error, EAppMsgType::YesNo, FText::FromString(Report + TEXT("\n\nClose Unreal now? (No: go on without the assets)")),
			FText::FromString(TEXT("SpeedSeat Flight: assets missing"))) == EAppReturnType::Yes)
		{
			FPlatformMisc::RequestExitWithStatus(true, 1);
		}
	}
};

IMPLEMENT_MODULE(FSpeedSeatFlightEditorModule, SpeedSeatFlightEditor);
