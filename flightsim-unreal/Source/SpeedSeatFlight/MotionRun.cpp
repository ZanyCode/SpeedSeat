// Clips of every single frame (-shotlist=<file> -motiondir=<folder>, MotionRecorder.h). A line is a line of a shot list and, behind
// semicolons, what happens in it:
//   name@hour, cam north, cam east, cam alt, yaw, pitch, fov[, plane ...] ; move=<n>,<e>,<up> ; yaw=<deg/s> ; frames=90 ; ...
//     move=n,e,up   the camera moves, m/s; it has been moving for a second when the clip begins
//     yaw= pitch=   the camera turns, degrees/s (also the head in a cockpit)
//     stop=<deg/s>  the camera has been turning like this for a second and stands still from the first frame on (ghosting)
//     fly=<m/s>     the aircraft moves along its heading
//     freeze        the world stands still: no wind, water, people. What still changes comes from the renderer
//     timespeed=<x> the sun moves, as in the game
//     vars=r.A=0+r.B=1   console variables for this scene only;   cmd=<console command>
//     settle=<s>    before it starts (4)
#include "CessnaPawn.h"
#include "FlightDayNight.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "ShaderCompiler.h"

ACessnaPawn::FMotionScene ACessnaPawn::ParseMotion(const FString& Line)
{
	FMotionScene M;
	TArray<FString> Parts;
	Line.ParseIntoArray(Parts, TEXT(";"));
	for (int32 i = 1; i < Parts.Num(); ++i)
	{
		FString Key = Parts[i].TrimStartAndEnd(), Value;
		Parts[i].TrimStartAndEnd().Split(TEXT("="), &Key, &Value);
		const float F = FCString::Atof(*Value);
		if (Key == TEXT("move"))
		{
			TArray<FString> P;
			Value.ParseIntoArray(P, TEXT(","));
			if (P.Num() == 3) M.CamSpeed = FVector(FCString::Atof(*P[0]), FCString::Atof(*P[1]), FCString::Atof(*P[2])) * 100.0;
		}
		else if (Key == TEXT("yaw")) M.YawRate = F;
		else if (Key == TEXT("pitch")) M.PitchRate = F;
		else if (Key == TEXT("stop")) M.Stop = F;
		else if (Key == TEXT("fly")) M.Fly = F;
		else if (Key == TEXT("timespeed")) M.TimeSpeed = F;
		else if (Key == TEXT("settle")) M.Settle = F;
		else if (Key == TEXT("frames")) M.Frames = FMath::Max(5, int32(F));
		else if (Key == TEXT("freeze")) M.bFreeze = true;
		else if (Key == TEXT("vars")) Value.ParseIntoArray(M.Vars, TEXT("+"));
		else if (Key == TEXT("cmd")) M.Cmds.Add(Value);
		else if (!Key.IsEmpty()) UE_LOG(LogTemp, Warning, TEXT("Motion: what is \"%s\"?"), *Parts[i]);
	}
	return M;
}

void ACessnaPawn::SetMotionVars(const TArray<FString>& List, TArray<FString>* Before)
{
	for (const FString& One : List)
	{
		FString N, V;
		IConsoleVariable* C = One.Split(TEXT("="), &N, &V) ? IConsoleManager::Get().FindConsoleVariable(*N) : nullptr;
		if (!C) { UE_LOG(LogTemp, Warning, TEXT("Motion: no variable %s"), *One); continue; }
		const FString Old = C->GetString();
		C->SetWithCurrentPriority(*V);
		if (Before) Before->Insert(N + TEXT("=") + Old, 0);
		UE_LOG(LogTemp, Display, TEXT("Motion: %s=%s (was %s)"), *N, *C->GetString(), *Old);
	}
}

FString ACessnaPawn::MotionPlace() const
{
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FVector P = Cam ? Cam->GetCameraLocation() * 0.01 : FVector::ZeroVector;
	return FString::Printf(TEXT("%s at %.0f %.0f %.0f %.0f m/s"), Model.IsWalker() ? TEXT("foot") : Model.IsJeep() ? TEXT("jeep") : Model.bJet ? TEXT("jet") : Model.IsHeli() ? TEXT("heli") : Model.IsModel() ? TEXT("model") : TEXT("cessna"),
		P.X, P.Y, P.Z, Model.VelBody.Size());
}

void ACessnaPawn::UpdateMotion(float Dt)
{
	constexpr int32 Lead = 60;
	FShot& S = Shots[ShotIndex];
	if (GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0 && !Motion->IsRecording())
	{
		if (ShotTimer > 0.f) S = MotionBase;      // it has been moved already
		UGameplayStatics::SetGlobalTimeDilation(this, 1.f);
		ShotTimer = 0.f;
		MotionFrame = -1;
		return;
	}
	const FMotionScene& M = MotionScenes[ShotIndex];
	if (ShotTimer == 0.f)
	{
		MotionBase = S;
		SetMotionVars(MotionBack, nullptr);
		MotionBack.Reset();
		SetMotionVars(M.Vars, &MotionBack);
		PlaceShot(S);
		AFlightDayNight::SetSpeed(M.TimeSpeed);
		if (APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0)) Cam->SetGameCameraCutThisFrame();
		for (const FString& C : M.Cmds) if (GEngine) GEngine->Exec(GetWorld(), *C);
		MotionFrame = -1;
		MotionSince = FPlatformTime::Seconds();
	}
	ShotTimer += FApp::GetDeltaTime();
	const float Settle = ShotIndex == 0 ? M.Settle + 8.f : M.Settle;
	if (MotionFrame < 0 && ShotTimer > Settle && FPlatformTime::Seconds() - MotionSince > FMath::Min(Settle, 4.f)) MotionFrame = 0;
	else if (MotionFrame >= 0) ++MotionFrame;
	if (MotionFrame == 0 && M.bFreeze) UGameplayStatics::SetGlobalTimeDilation(this, 0.0001f);

	// seconds since the clip began, before that negative
	const float T = float((FMath::Max(MotionFrame, 0) - Lead) * FMotionRecorder::Step);
	S.CamUe = MotionBase.CamUe + M.CamSpeed * T;
	S.CamRot = MotionBase.CamRot + FRotator(M.PitchRate * T, M.YawRate * T + M.Stop * FMath::Min(T, 0.f), 0.f);
	if (M.Fly != 0.f && S.bPlane)
	{
		const float A = FMath::DegreesToRadians(S.PlaneHeading);
		Model.PosNed = S.PlaneNed + FVector(FMath::Cos(A), FMath::Sin(A), 0.0) * M.Fly * T;
		SyncTransform(false);
	}
	AnimateParts(Dt);
	if (MotionFrame == Lead)
	{
		FString Name = S.Name;
		Name.Split(TEXT("@"), &Name, nullptr);
		Motion->Start(Name, M.Frames);
	}
	if (MotionFrame <= Lead || Motion->IsRecording()) return;
	UGameplayStatics::SetGlobalTimeDilation(this, 1.f);
	ShotTimer = 0.f;
	MotionFrame = -1;
	S = MotionBase;
	if (ShotIndex + 1 < Shots.Num()) { ++ShotIndex; return; }
	Motion->Finish();
	UE_LOG(LogTemp, Display, TEXT("Motion: %d clips done"), Shots.Num());
	if (GEngine) GEngine->Exec(GetWorld(), TEXT("quit"));
}
