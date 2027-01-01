#include "MotionRecorder.h"
#include "Async/Async.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "IImageWrapperModule.h"
#include "ImageUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "UnrealClient.h"

TUniquePtr<FMotionRecorder> FMotionRecorder::Create()
{
	const TCHAR* Cmd = FCommandLine::Get();
	TUniquePtr<FMotionRecorder> R = MakeUnique<FMotionRecorder>();
	FParse::Value(Cmd, TEXT("motiondir="), R->Dir, false);
	FParse::Value(Cmd, TEXT("hitchlog="), R->HitchFile, false);
	if (R->Dir.IsEmpty() && R->HitchFile.IsEmpty()) return nullptr;
	if (R->Dir.IsEmpty())
	{
		R->HitchText = TEXT("kind,game_s,ms,place\n");
		return R;
	}
	R->Dir = FPaths::ConvertRelativePathToFull(R->Dir);
	FString Times;
	if (FParse::Value(Cmd, TEXT("motionat="), Times, false))
	{
		TArray<FString> P;
		Times.ParseIntoArray(P, TEXT(","));
		for (const FString& T : P) R->At.Add(FCString::Atof(*T));
		R->At.Sort();
	}
	FParse::Value(Cmd, TEXT("motionevery="), R->Every);
	FParse::Value(Cmd, TEXT("motionfor="), R->Until);
	FParse::Value(Cmd, TEXT("motionframes="), R->BurstFrames);
	R->bHud = FParse::Param(Cmd, TEXT("motionhud"));
	FApp::SetFixedDeltaTime(Step);
	FApp::SetUseFixedTimeStep(true);
	FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));      // the pictures are packed on other threads
	R->Handle = UGameViewportClient::OnScreenshotCaptured().AddRaw(R.Get(), &FMotionRecorder::Frame);
	return R;
}

FMotionRecorder::~FMotionRecorder()
{
	if (Handle.IsValid()) UGameViewportClient::OnScreenshotCaptured().Remove(Handle);
	if (Left > 0) CloseClip();
	while (Pending > 0) FPlatformProcess::Sleep(0.01f);
	if (!HitchFile.IsEmpty()) FFileHelper::SaveStringToFile(HitchText, *HitchFile);
}

double FMotionRecorder::RealSinceClip() const
{
	return FPlatformTime::Seconds() - ClipEnd;
}

void FMotionRecorder::Finish()
{
	while (Pending > 0) FPlatformProcess::Sleep(0.01f);
}

void FMotionRecorder::Start(const FString& Name, int32 Count)
{
	if (Left > 0) CloseClip();
	Clip = FPaths::Combine(Dir, Name);
	IFileManager::Get().DeleteDirectory(*Clip, false, true);      // frames of an earlier, longer clip must not stay
	IFileManager::Get().MakeDirectory(*Clip, true);
	Rows = TEXT("frame,game_s,delta_s,real_ms,x_m,y_m,z_m,pitch,yaw,roll,fov\n");
	Left = Count;
	Number = 0;
	UE_LOG(LogTemp, Display, TEXT("Motion clip %s, %d frames, at %.1f s"), *Name, Count, Time);
	FScreenshotRequest::RequestScreenshot(FPaths::Combine(Clip, TEXT("x.png")), false, false);
}

void FMotionRecorder::CloseClip()
{
	FFileHelper::SaveStringToFile(Rows, *FPaths::Combine(Clip, TEXT("frames.csv")));
	Left = 0;
	ClipEnd = FPlatformTime::Seconds();
}

void FMotionRecorder::Frame(int32 W, int32 H, const TArray<FColor>& Pixels)
{
	if (Left <= 0) return;
	while (Pending > 24) FPlatformProcess::Sleep(0.002f);      // 8 MB each
	TSharedRef<TArray<FColor>, ESPMode::ThreadSafe> Copy = MakeShared<TArray<FColor>, ESPMode::ThreadSafe>(Pixels);
	const FString File = FPaths::Combine(Clip, FString::Printf(TEXT("%04d.png"), Number));
	++Pending;
	Async(EAsyncExecution::ThreadPool, [this, Copy, File, W, H]()
	{
		for (FColor& C : *Copy) C.A = 255;
		TArray64<uint8> Png;
		FImageUtils::PNGCompressImageArray(W, H, TArrayView64<const FColor>(Copy->GetData(), Copy->Num()), Png);
		FFileHelper::SaveArrayToFile(Png, *File);
		--Pending;
	});
	const double Now = FPlatformTime::Seconds();
	if (const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(World.Get(), 0))
	{
		const FMinimalViewInfo V = Cam->GetCameraCacheView();
		Rows += FString::Printf(TEXT("%d,%.4f,%.5f,%.1f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.2f\n"), Number, Time, FApp::GetDeltaTime(), (Now - LastReal) * 1000.0,
			V.Location.X / 100.0, V.Location.Y / 100.0, V.Location.Z / 100.0, V.Rotation.Pitch, V.Rotation.Yaw, V.Rotation.Roll, V.FOV);
	}
	++Number;
	if (--Left <= 0) CloseClip();
}

void FMotionRecorder::Tick(UWorld* InWorld, const FString& Where)
{
	World = InWorld;
	if (Dir.IsEmpty()) { Hitches(Where); return; }
	Time += FApp::GetDeltaTime();
	if (Left > 0) FScreenshotRequest::RequestScreenshot(FPaths::Combine(Clip, TEXT("x.png")), false, false);
	else
	{
		// not faster than real time
		const double Wait = LastReal + Step - FPlatformTime::Seconds();
		if (Wait > 0 && Wait < Step * 2) FPlatformProcess::SleepNoStats(float(Wait));
		bool bNow = false;
		if (At.Num() && Time >= At[0]) { bNow = true; At.RemoveAt(0); }
		else if (Every > 0.f && Time >= Every * (Bursts + 1)) bNow = true;
		if (bNow)
		{
			++Bursts;
			Start(FString::Printf(TEXT("t%05.0f"), Time * 10.0), BurstFrames);
			UE_LOG(LogTemp, Display, TEXT("Motion clip is at %s"), *Where);
		}
		else if (Until > 0.f && Time >= Until) { Until = 0.f; if (GEngine) GEngine->Exec(InWorld, TEXT("quit")); }
	}
	LastReal = FPlatformTime::Seconds();
}

void FMotionRecorder::Hitches(const FString& Where)
{
	const double Now = FPlatformTime::Seconds(), Real = LastReal > 0 ? Now - LastReal : 0;
	LastReal = Now;
	if (Real <= 0) return;
	Time += Real;
	if (Real > 0.05) HitchText += FString::Printf(TEXT("hitch,%.2f,%.1f,%s\n"), Time, Real * 1000.0, *Where);
	Window.Add(float(Real));
	Total += Real;
	if (Total < 10.0) return;
	Window.Sort();
	HitchText += FString::Printf(TEXT("10s,%.2f,%.2f,%s;median %.2f ms;99%% %.2f ms;worst %.1f ms;%d frames\n"), Time, Total / Window.Num() * 1000.0, *Where,
		Window[Window.Num() / 2] * 1000.f, Window[FMath::Min(Window.Num() * 99 / 100, Window.Num() - 1)] * 1000.f, Window.Last() * 1000.f, Window.Num());
	Window.Reset();
	Total = 0;
	FFileHelper::SaveStringToFile(HitchText, *HitchFile);
}
