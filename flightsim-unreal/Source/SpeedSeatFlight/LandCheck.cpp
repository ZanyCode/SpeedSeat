// -landcheck: the whole visit with the real physics and the real key: touchdown on Isla Tormenta, out, a run into the camp and back, in again, take-off.
// With -footpilot the garrison fights: knocked out once, awake beside the aircraft, all waves beaten, then back and away.
// Logs "LandCheck: ok ..." or "LandCheck: FAILED ...", takes pictures and quits. With -aircraft=cessna or eurofighter.
#include "CessnaPawn.h"
#include "FlightMap.h"
#include "FootFight.h"
#include "FortState.h"
#include "GameFramework/PlayerController.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

void ACessnaPawn::UpdateLandCheck(float Dt)
{
	const float Before = CheckTime;
	CheckTime += Dt;
	auto At = [&](float T) { return Before < T && CheckTime >= T; };
	auto Picture = [this](const TCHAR* What)
	{
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FString::Printf(TEXT("landcheck_%s_%s.png"), Model.bJet || (Parked && Parked->bJet) ? TEXT("jet") : TEXT("cessna"), What)), true, false);
	};
	auto Next = [this]() { ++CheckStep; CheckTime = 0.f; LandStuck = 0.f; LandLast = Model.PosNed; };
	auto Must = [](bool bOk, const FString& What) { UE_LOG(LogTemp, Display, TEXT("LandCheck: %s %s"), bOk ? TEXT("ok") : TEXT("FAILED"), *What); };
	auto Quit = [this]() { bLandCheck = false; if (APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->ConsoleCommand(TEXT("quit")); };
	const FFlightMap::FRunway& Rw = FFlightMap::Get().Runways.Last();
	const FVector Along(FMath::Cos(FMath::DegreesToRadians(Rw.Heading)), FMath::Sin(FMath::DegreesToRadians(Rw.Heading)), 0.0);
	float Roll, Pitch, Heading;
	Model.GetEulerDeg(Roll, Pitch, Heading);
	// wings level, on the centre line, nose at Want degrees
	auto Hold = [&](float Want)
	{
		const FVector Off = Model.PosNed - FVector(Rw.N, Rw.E, 0.0);
		const float Side = float(Along.X * Off.Y - Along.Y * Off.X), Err = FRotator::NormalizeAxis(Rw.Heading - FMath::Clamp(Side * 0.5f, -5.f, 5.f) - Heading);
		Model.Controls.Aileron = FMath::Clamp(-0.03f * Roll - 0.25f * float(Model.Omega.X), -1.f, 1.f);
		Model.Controls.Elevator = FMath::Clamp(0.08f * (Want - Pitch) - 0.8f * float(Model.Omega.Y), -1.f, 1.f);
		Model.Controls.Rudder = Model.bOnGround ? FMath::Clamp(0.06f * Err - 0.5f * float(Model.Omega.Z), -1.f, 1.f) : 0.f;
	};
	const bool bFight = FParse::Param(FCommandLine::Get(), TEXT("footpilot"));
	const UFootFight* Foot = UFootFight::Get(this);
	if (UFortState* F = UFortState::Get(this)) F->bHostile = bFight && CheckStep >= 1 && CheckStep <= 5;
	if (CheckTime > (bFight && CheckStep == 3 ? 480.f : 150.f)) { Must(false, FString::Printf(TEXT("step %d does not end"), CheckStep)); Quit(); return; }

	if (CheckStep < 0)
	{
		FVector P = FVector(Rw.N, Rw.E, 0.0) - Along * (Rw.Length * 0.5 - 120.0);
		P.Z = -100.0;
		const FGroundSample G = QueryGround(P);
		if (CheckTime < 12.f || !G.bRunway) return;      // the island comes in after the start
		P.Z = G.GroundDown;
		Model.ResetOnRunway(P, Rw.Heading);
		Model.PosNed.Z -= 2.5;
		Model.VelBody = FVector(Model.bJet ? 68.0 : 28.0, 0.0, 0.8);
		SyncTransform();
		Next();
	}
	else if (CheckStep == 0)     // touchdown and roll out
	{
		Hold(Model.bOnGround ? 0.f : Model.bJet ? 8.f : 4.f);
		Model.Controls.Throttle = 0.f;
		Model.Controls.Brake = Model.bOnGround ? 0.8f : 0.f;
		if (!(CanGetOut() && CheckTime > 3.f)) return;
		UE_LOG(LogTemp, Display, TEXT("LandCheck: broken by the landing: %d, engine dead %d"), Model.Damage.Any(), Model.Damage.EngineDead());
		Must(!Model.bCrashed, FString::Printf(TEXT("stands after %.0f s, %.0f m from the touchdown"), CheckTime, FVector::Dist2D(Model.PosNed, LandLast)));
		Next();
	}
	else if (CheckStep == 1)     // the notice how to get out
	{
		Hold(0.f);
		Model.Controls.Throttle = 0.f;
		Model.Controls.Brake = 1.f;
		if (At(3.f)) Picture(TEXT("1_stands"));
		if (At(4.f)) bPressUse = true;
		if (CheckTime < 5.f) return;
		Must(Model.IsWalker() && Parked.IsValid(), TEXT("on foot, the aircraft stays"));
		if (!Model.IsWalker()) { Quit(); return; }
		CheckLanded = Parked->PosNed;
		Next();
	}
	else if (CheckStep == 2)
	{
		Must(CanGetIn(), TEXT("can get in again at once"));
		Picture(TEXT("2_out"));
		Next();
	}
	else if (CheckStep == 3 || CheckStep == 4)     // to the middle of the camp, then back; around what is in the way
	{
		if (bFight && Foot && CheckStep == 3)
		{
			const bool bAwake = Foot->Wakes > 0;
			if (bAwake && !bLandAwake)
			{
				Must(CanGetIn(), FString::Printf(TEXT("knocked out after %.0f s, awake beside the aircraft"), CheckTime));
				Picture(TEXT("3_awake"));
			}
			bLandAwake = bAwake;
			if (At(6.f)) Picture(TEXT("3_fight"));
			if (Foot->Game().Phase != EFootPhase::Won) return;
			Picture(TEXT("4_won"));
			Must(bAwake, FString::Printf(TEXT("beat the garrison after %.0f s, %d points"), CheckTime, Foot->Game().Player.Points));
			Next();
			return;
		}
		const FVector To = CheckStep == 3 ? FVector(UFortState::Centre.X * 0.01, UFortState::Centre.Y * 0.01, 0.0) : CheckLanded;
		const FVector D = To - Model.PosNed;
		LandStuck -= Dt;
		if (FMath::FloorToInt32(Before) != FMath::FloorToInt32(CheckTime))
		{
			const float Went = float(FVector::Dist2D(Model.PosNed, LandLast));
			LandWalked += Went;
			if (Went < 1.2f && CheckTime > 2.f) LandStuck = 2.5f;
			LandLast = Model.PosNed;
		}
		Model.Walk.HeadingDeg = float(FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)));
		LandFar = FMath::Max(LandFar, float(FVector::Dist2D(Model.PosNed, CheckLanded)));
		if (CheckStep == 3)
		{
			if (At(15.f)) Picture(TEXT("3_on_the_way"));
			if (CheckTime < 45.f && D.Size2D() > 5.0) return;
			Picture(TEXT("4_camp"));
			Must(LandFar > 100.f && !Model.bSwimming, FString::Printf(TEXT("%.0f m away from the aircraft on foot"), LandFar));
			Next();
			return;
		}
		if (!CanGetIn()) return;
		Must(FVector::Dist(Parked->PosNed, CheckLanded) < 0.05, FString::Printf(TEXT("back at the aircraft after %.0f m, it has not moved"), LandWalked));
		Next();
	}
	else if (CheckStep == 5)
	{
		if (At(1.f)) Picture(TEXT("5_back"));
		if (At(2.f)) bPressUse = true;
		if (CheckTime < 3.f) return;
		Must(!Model.IsWalker() && !Parked && !Model.Damage.EngineDead(), TEXT("sits in it again, the engine works"));
		if (Model.IsWalker()) { Quit(); return; }
		Next();
	}
	else if (CheckStep == 6)     // away
	{
		const float V = float(Model.VelBody.Size());
		Model.Controls.bParkingBrake = false;
		Model.Controls.Brake = 0.f;
		Model.Controls.Throttle = 1.f;
		Hold(V > (Model.bJet ? 72.f : 28.f) ? (Model.bJet ? 12.f : 7.f) : 0.f);
		if (AltitudeAglM < 80.f && !Model.bCrashed) return;
		Picture(TEXT("6_away"));
		Must(!Model.bCrashed, FString::Printf(TEXT("in the air again after %.0f s, %.0f kt, crashed %d"), CheckTime, V * 1.9438f, Model.bCrashed));
		Next();
	}
	else if (CheckTime > 2.f)
	{
		UE_LOG(LogTemp, Display, TEXT("LandCheck: done"));
		Quit();
	}
}
