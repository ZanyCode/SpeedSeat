// The fight on foot: what every shot and every hit sets off, picture and sound in the same frame (Tools/dev/FOOT.md, "What makes a hit
// satisfying"). Part of UFootFight; the sprites are drawn by UFortEffects together with all others.
#include "FootFight.h"

#include "CessnaPawn.h"
#include "Engine/World.h"
#include "FootState.h"
#include "FortSound.h"

namespace
{
	constexpr float BallCell = 28.f;                     // Tools/make_fort_fx.py; Glow -2 = round spot, -3 = glare, -5 = ring
	const FLinearColor Gold(1.f, 0.82f, 0.22f), Warm(1.f, 0.80f, 0.45f), Cloth(0.72f, 0.62f, 0.45f);
}

void UFootFight::Say(const TCHAR* Title, const TCHAR* Sub, float Seconds)
{
	Banner = Title;
	Under = Sub;
	BannerAge = 0.f;
	BannerFor = Seconds;
}

void UFootFight::Sound(const TCHAR* Name, const FVector* Where, float Gain, float Pitch)
{
	if (UFortSound* S = UFortSound::Get(this)) S->PlayFoot(Name, Where, Gain, Pitch);
}

UFootFight::FBit& UFootFight::Bit(FBit::EKind K, const FVector& At, const FVector3f& V, float Life)
{
	if (Bits.Num() > 400) Bits.RemoveAt(0, 40);
	FBit& B = Bits.AddDefaulted_GetRef();
	B.Kind = K;
	B.P = At;
	B.V = V;
	B.Life = Life;
	B.Turn = Rnd.FRandRange(0.f, 6.28f);
	return B;
}

/** Sparks and small clouds from one point. */
void UFootFight::Burst(const FVector& At, const FVector3f& Dir, int32 Sparks, int32 Dust, float Speed, const FLinearColor& Hot, const FLinearColor& Cloud, float Size)
{
	for (int32 K = 0; K < Sparks; ++K)
	{
		FBit& B = Bit(FBit::Spark, At, (Dir * 0.8f + FVector3f(Rnd.VRand())) * Speed * Rnd.FRandRange(0.3f, 1.f), Rnd.FRandRange(0.16f, 0.42f));
		B.S0 = 1.3f;
		B.Fall = 900.f;
		B.C = Hot;
	}
	for (int32 K = 0; K < Dust; ++K)
	{
		FBit& B = Bit(FBit::Dust, At + FVector(Dir) * 4.0, Dir * Rnd.FRandRange(0.05f, 0.35f) * Speed + FVector3f(Rnd.VRand()) * 60.f, Rnd.FRandRange(0.35f, 0.6f));
		B.S0 = Size * 0.22f;
		B.S1 = Size;
		B.Brake = 4.f;
		B.Fall = 30.f;
		B.Bright = 0.5f;
		B.C = Cloud;
	}
}

void UFootFight::Tell(ACessnaPawn& P)
{
	UFootState* St = UFootState::Get(this);
	auto Flash = [this](const FVector& At, float Size, float Life, float Bright, const FLinearColor& C) { FBit& F = Bit(FBit::Flash, At, FVector3f::ZeroVector, Life); F.S0 = Size; F.Bright = Bright; F.C = C; };
	for (const FFootEvent& E : Rules.Events)
	{
		switch (E.Kind)
		{
		case FFootEvent::Hit: HitFx(E.HitInfo); break;
		case FFootEvent::Fire:
		{
			const bool bBig = E.Weapon == EFootWeapon::Blunderbuss;
			Sound(bBig ? TEXT("blunder") : TEXT("rifle"));
			const float Less = FMath::Lerp(1.f, 0.6f, Rules.Player.Aim);
			KickPitch += (bBig ? 3.2f : 0.42f) * Less;
			KickYaw += (bBig ? 0.8f : 0.22f) * Less * Rnd.FRandRange(-1.f, 1.f);
			KickBack = FMath::Min(KickBack + (bBig ? 1.f : 0.45f), 1.f);
			FVector Eye;
			FRotator R;
			P.WalkEye(Eye, R);
			Flash(FMath::Lerp(Eye, E.At + E.Dir * (bBig ? 60.0 : 45.0), HandSize), (bBig ? 34.f : 15.f) * HandSize, bBig ? 0.09f : 0.05f, 1.4f, FLinearColor(1.f, 0.62f, 0.22f));
			for (int32 K = 0; K < (bBig ? 5 : 1); ++K)
			{
				FBit& B = Bit(FBit::Dust, E.At + E.Dir * 60.0, FVector3f(E.Dir) * Rnd.FRandRange(100.f, 420.f) + FVector3f(Rnd.VRand()) * 40.f, 0.45f);
				B.S0 = 4.f;
				B.S1 = bBig ? 26.f : 14.f;
				B.Bright = bBig ? 0.16f : 0.08f;
				B.Fall = -40.f;
				B.Brake = 5.f;
				B.C = FLinearColor(0.85f, 0.83f, 0.80f);
			}
			break;
		}
		case FFootEvent::EnemyFire:
			Sound(TEXT("enemy"), &E.At);
			Flash(E.At, 45.f, 0.10f, 1.f, FLinearColor(1.f, 0.35f, 0.10f));
			if (FShown* S = Shown.Find(E.Number)) S->Jerk = 1.f;
			break;
		case FFootEvent::Impact:
		{
			if (E.Weapon == EFootWeapon::Coconut) Sound(TEXT("bounce"), &E.At);
			else if (E.Weapon != EFootWeapon::Blunderbuss || Rnd.FRand() < 0.3f) Sound(*E.What.ToString(), &E.At);
			const bool bHard = E.What == TEXT("metal") || E.What == TEXT("stone");
			const FLinearColor C = E.What == TEXT("water") ? FLinearColor(0.9f, 0.95f, 1.f) : E.What == TEXT("sand") ? FLinearColor(0.74f, 0.62f, 0.44f) : E.What == TEXT("wood") ? FLinearColor(0.50f, 0.36f, 0.22f) : FLinearColor(0.62f, 0.60f, 0.57f);
			Burst(E.At, FVector3f(E.Dir), bHard ? 4 : 0, 2, 450.f, FLinearColor(1.f, 0.72f, 0.35f), C, E.What == TEXT("water") ? 40.f : 26.f);
			break;
		}
		case FFootEvent::Blast:
		{
			Sound(TEXT("coco"), &E.At);
			Flash(E.At + FVector(0, 0, 40), 330.f, 0.16f, 1.8f, FLinearColor(1.f, 0.72f, 0.32f));
			FBit& G = Bit(FBit::Ring, E.At + FVector(0, 0, 30), FVector3f::ZeroVector, 0.28f);
			G.S0 = 40.f;
			G.S1 = E.Amount * 100.f;
			G.C = FLinearColor(1.f, 0.85f, 0.6f);
			Burst(E.At + FVector(0, 0, 25), FVector3f(0, 0, 0.7f), 16, 12, 1400.f, FLinearColor(1.f, 0.78f, 0.35f), FLinearColor(0.93f, 0.89f, 0.82f), 105.f);
			const float Near = 1.f - FMath::Clamp(float(FVector::Dist(E.At, LastFeet)) / 2200.f, 0.f, 1.f);
			if (Near > 0.f) { ShakeAge = 0.f; ShakeSize = 2.6f * Near; }
			break;
		}
		case FFootEvent::Hurt:
			Sound(TEXT("hurt"));
			Stings.Add({ E.At, 0.f });
			ShakeAge = 0.f;
			ShakeSize = 2.f;
			break;
		case FFootEvent::Phase:
			if (E.New == EFootPhase::Down) { Sound(TEXT("down")); Say(TEXT("Aua!"), TEXT("Du wachst gleich wieder auf. Wer von ihnen K.O. ist, bleibt K.O."), 2.4f); }
			if (E.New == EFootPhase::Won) { Sound(TEXT("chord")); Say(TEXT("Geschafft! Sie geben auf"), TEXT("Du bist jetzt ihr Gast. Schau dich in Ruhe um."), 7.f); }
			break;
		case FFootEvent::Wake:
			P.StandAt(WakeNed, WakeHeading);
			++Wakes;
			bHaveFeet = false;
			break;
		case FFootEvent::Wave:
			if (UFortSound* S = UFortSound::Get(this)) S->Play(EFortSfx::Whistle, LastFeet + FVector(2500, 0, 200));
			if (E.Number > 1) Sound(TEXT("chord"), nullptr, 0.6f);
			Say(*FString::Printf(TEXT("Welle %d von %d"), E.Number, FFootRules::Waves), E.Number == 1 ? TEXT("Schieß sie um! Nach vier Sekunden ohne Treffer geht es dir wieder besser") : E.Number == 2 ? TEXT("Jetzt kommen auch dicke Brocken") : TEXT("Die letzten, mit ihrem Chef in Rot"), 3.2f);
			break;
		case FFootEvent::Say:
			if (E.What == TEXT("shout")) Sound(TEXT("shout"), &E.At);
			else if (E.What == TEXT("near_miss")) Sound(TEXT("whiz"), &E.At);
			else if (E.What == TEXT("dry")) Sound(TEXT("dry"));
			else if (E.What == TEXT("switch")) Sound(TEXT("switch"));
			else if (E.What == TEXT("throw")) { Sound(TEXT("throw")); ThrowAge = 0.f; }
			else if (E.What == TEXT("reload")) Sound(Rules.Player.Weapon == EFootWeapon::Blunderbuss ? TEXT("load") : TEXT("reload"));
			break;
		}
		if (St) St->OnEvent.Broadcast(E);
	}
}

/** The heart of it: everything in the same frame as the shot. */
void UFootFight::HitFx(const FFootHit& H)
{
	const bool bHead = H.Part == EFootPart::Head;
	const float Higher = float(FMath::Min(H.Combo, 8));
	Sound(TEXT("tick"), nullptr, 1.f, 1.f + 0.06f * Higher);
	if (bHead) Sound(TEXT("ding"), nullptr, 0.9f, 1.f + 0.04f * Higher);
	if (H.bOut)
	{
		Sound(TEXT("thump"));
		Sound(TEXT("tumble"), &H.At);
		Sound(TEXT("stars"), &H.At, 0.7f);
		ComboAge = OutAge = 0.f;
	}
	else Sound(TEXT("grunt"), &H.At);
	if (Mark.Age > 0.03f || H.bOut || bHead) Mark = { 0.f, bHead, H.bOut };
	Pops.Add({ H.At + FVector(0, 0, 24), H.Points, 0.f, bHead, H.bOut });
	if (Pops.Num() > 16) Pops.RemoveAt(0);

	FBit& F = Bit(FBit::Flash, H.At, FVector3f::ZeroVector, H.bOut ? 0.12f : 0.07f);
	F.S0 = H.bOut ? 62.f : bHead ? 42.f : 26.f;
	F.C = bHead ? FLinearColor(1.f, 0.88f, 0.35f) : FLinearColor(1.f, 0.95f, 0.85f);
	F.Bright = H.bOut ? 1.5f : 1.f;
	Burst(H.At, -FVector3f(H.Dir), H.bOut ? 22 : bHead ? 14 : 8, H.bOut ? 6 : 3, H.bOut ? 900.f : 620.f, bHead ? Gold : Warm, Cloth, H.bOut ? 42.f : 24.f);
	if (H.bOut)
	{
		FBit& G = Bit(FBit::Ring, H.At, FVector3f::ZeroVector, 0.22f);
		G.S0 = 15.f;
		G.S1 = 130.f;
		G.C = FLinearColor(1.f, 0.9f, 0.6f);
	}
	if (H.bHelmetOff)
	{
		FHelmet X;
		X.P = H.At + FVector(0, 0, 10);
		X.V = H.Dir * Rnd.FRandRange(180.f, 330.f) + FVector(Rnd.FRandRange(-90.f, 90.f), Rnd.FRandRange(-90.f, 90.f), Rnd.FRandRange(420.f, 560.f));
		X.Spin = FRotator(Rnd.FRandRange(-900.f, 900.f), Rnd.FRandRange(-500.f, 500.f), Rnd.FRandRange(-900.f, 900.f));
		const FFootEnemy* E = Rules.Enemies.FindByPredicate([&H](const FFootEnemy& Q) { return Q.Id == H.Enemy; });
		X.Floor = E ? float(E->Pos.Z) + 9.f : float(H.At.Z) - 160.f;
		Helmets.Add(X);
		if (Helmets.Num() > 10) Helmets.RemoveAt(0);
	}
	if (FShown* S = Shown.Find(H.Enemy)) S->Jerk = 1.f;
}

void UFootFight::Sprites(float Dt, const FVector& Eye, const FVector& Base, TArray<FFortSprite>& Out)
{
	// the displays live by the same clock
	BannerAge += Dt; Mark.Age += Dt; OutAge += Dt; ComboAge += Dt; ShakeAge += Dt;
	for (int32 K = Pops.Num() - 1; K >= 0; --K) if ((Pops[K].Age += Dt) > 0.9f) Pops.RemoveAt(K);
	for (int32 K = Stings.Num() - 1; K >= 0; --K) if ((Stings[K].Age += Dt) > 1.6f) Stings.RemoveAt(K);
	if (!bReady) return;

	auto Shine = [&](const FVector& At, float Half, const FLinearColor& C, float Heat, float Shape) -> FFortSprite&
	{
		FFortSprite& S = Out.AddDefaulted_GetRef();
		S.Pos = FVector3f(At - Base);
		S.Half = Half;
		S.Cell = S.NextCell = BallCell;
		S.Tint = FLinearColor(C.R, C.G, C.B, 1.f);
		S.Heat = Heat;
		S.Glow = Shape;
		S.Soft = FMath::Min(Half, 20.f);
		return S;
	};
	auto Streak = [&](const FVector& A, const FVector& B, float Half, const FLinearColor& C, float Heat)
	{
		const FVector Way = (B - A) * 0.5;
		Shine(A + Way, Half, C, Heat, -2.f).Axis = FVector3f(Way) + FVector3f(Way.GetSafeNormal(1e-6, FVector::UpVector)) * Half;
	};

	for (int32 K = Bits.Num() - 1; K >= 0; --K)
	{
		FBit& B = Bits[K];
		if ((B.Age += Dt) >= B.Life) { Bits.RemoveAtSwap(K); continue; }
		const float X = B.Age / B.Life, Slow = FMath::Exp(-B.Brake * Dt);
		const FVector Old = B.P;
		B.V = B.V * Slow - FVector3f(0, 0, B.Fall * Dt);
		B.P += FVector(B.V) * Dt;
		const float Dist = float(FVector::Dist(B.P, Eye));
		switch (B.Kind)
		{
		case FBit::Flash:
			Shine(B.P, B.S0 * (0.8f + 0.5f * X), B.C, 1.5f * B.Bright * FMath::Square(1.f - X), -3.f);
			Shine(B.P, B.S0 * 0.42f, FLinearColor(1.f, 0.96f, 0.85f), 4.f * B.Bright * FMath::Square(1.f - X), -2.f);
			break;
		case FBit::Ring: Shine(B.P, FMath::Lerp(B.S0, B.S1, 1.f - FMath::Square(1.f - X)), B.C, 0.9f * FMath::Square(1.f - X), -5.f); break;
		case FBit::Spark: Streak(B.P - FVector(B.V) * 0.022, B.P, FMath::Max(B.S0, Dist * 0.0009f), B.C, 3.f * (1.f - X * X)); break;
		case FBit::Dust:
		{
			FFortSprite& S = Out.AddDefaulted_GetRef();
			S.Pos = FVector3f(B.P - Base);
			S.Half = FMath::Lerp(B.S0, B.S1, FMath::Sqrt(X));
			S.Cell = X * 6.9f;
			S.NextCell = FMath::Min(FMath::FloorToFloat(S.Cell) + 1.f, 7.f);
			S.Turn = B.Turn;
			S.Tint = FLinearColor(B.C.R, B.C.G, B.C.B, B.Bright * FMath::Square(1.f - X));
			S.Glow = 0.25f;
			S.Soft = 12.f;
			break;
		}
		}
	}

	for (const FFootShot& S : Rules.Shots)
	{
		const FVector Dir = S.Vel.GetSafeNormal();
		if (S.bEnemy)
		{
			// large, slow and bright: to be seen in time
			const float Dist = float(FVector::Dist(S.Pos, Eye)), Half = FMath::Max(FFootRules::BallRadius * 0.62f, Dist * 0.004f);
			Shine(S.Pos, Half * 3.2f, FLinearColor(1.f, 0.30f, 0.06f), 0.9f, -3.f);
			Shine(S.Pos, Half, FLinearColor(1.f, 0.72f, 0.35f), 5.f, -2.f);
			Streak(S.Pos - Dir * FMath::Min(S.Age * 1700.f, 160.f), S.Pos, Half * 0.55f, FLinearColor(1.f, 0.36f, 0.08f), 1.6f);
		}
		else if (S.Weapon == EFootWeapon::Coconut)
		{
			const FVector Fuse = S.Pos + FVector(0, 0, 9);
			Shine(Fuse, 11.f + 4.f * FMath::Sin(S.Age * 60.f), FLinearColor(1.f, 0.7f, 0.25f), 2.4f, -3.f);
		}
		else Streak(S.Pos, S.Pos + Dir * 260.0, FMath::Max(0.8f, float(FVector::Dist(S.Pos, Eye)) * 0.0007f), FLinearColor(1.f, 0.86f, 0.5f), 1.7f);
	}

	// stars round the heads of those who are out
	const double Now = GetWorld()->GetTimeSeconds();
	for (const FFootEnemy& E : Rules.Enemies)
	{
		const bool bStars = (E.Do == EFootDo::Tumble && E.DoFor > 0.7f) || E.Do == EFootDo::Dazed;
		if (E.Do == EFootDo::Aim && E.DoFor < 0.5f) Shine(E.Muzzle, 26.f * FMath::Sin(E.DoFor * 2.f * PI), FLinearColor(1.f, 0.95f, 0.8f), 2.f, -3.f);      // the glint: he is about to shoot
		if (!bStars || FVector::DistSquared(E.Pos, Eye) > FMath::Square(6000.0)) continue;
		const FVector Head = E.Pos + FVector(0, 0, E.Do == EFootDo::Dazed ? 92.0 : 45.0);
		for (int32 K = 0; K < 4; ++K)
		{
			const double A = Now * 3.4 + E.Id + K * HALF_PI;
			const FVector At = Head + FVector(FMath::Cos(A) * 24.0, FMath::Sin(A) * 24.0, 3.0 * FMath::Sin(A * 2.0));
			Shine(At, 6.f, Gold, 1.6f, -3.f);
			Shine(At, 2.2f, FLinearColor(1.f, 0.95f, 0.6f), 5.f, -2.f);
		}
	}
}
