#include "WalkSound.h"

using namespace FlightAudio;

FWalkSoundGen::FWalkSoundGen(float InSampleRate) : Sr(InSampleRate), Dt(1.f / InSampleRate) {}

void FWalkSoundGen::Burst(float Wait, float Attack, float Length, float Gain, float LowHz, float HighHz, float Grain)
{
	FBurst& B = Bursts[Next];
	Next = (Next + 1) % UE_ARRAY_COUNT(Bursts);
	B = FBurst();
	const float Var = R.Range(0.85f, 1.18f);      // no two steps are the same
	B.Wait = Wait;
	B.Attack = Attack;
	B.Length = Length * R.Range(0.85f, 1.2f);
	B.Gain = Gain * R.Range(0.8f, 1.15f);
	B.Grain = Grain;
	B.Lo.Hp(LowHz * Var, 0.7f, Sr);
	B.Hi.Lp(FMath::Min(HighHz * Var, 0.45f * Sr), 0.7f, Sr);
}

void FWalkSoundGen::Step(float Loud)
{
	Side = -Side;
	const float Roll = FMath::Lerp(0.09f, 0.035f, FMath::Clamp(P.StepSpeed / 6.f, 0.f, 1.f));      // from heel to sole
	if (P.Water > 0.05f)
	{
		Burst(0.f, 0.01f, 0.10f + 0.10f * P.Water, Loud * (0.5f + 0.4f * P.Water), 350.f, 4200.f, 0.35f);
		Burst(Roll, 0.03f, 0.22f, Loud * 0.35f, 900.f, 7000.f, 0.6f);
		return;
	}
	Thud = Loud * (P.Ground == EWalkGround::Wood ? 0.8f : P.Ground == EWalkGround::Sand ? 0.25f : 0.4f);
	ThudHz = P.Ground == EWalkGround::Wood ? R.Range(120.f, 160.f) : R.Range(62.f, 85.f);
	ThudPh = 0.f;
	switch (P.Ground)
	{
	case EWalkGround::Sand:
		Burst(0.f, 0.015f, 0.10f, Loud * 0.5f, 500.f, 3500.f, 0.3f);
		Burst(Roll, 0.02f, 0.13f, Loud * 0.4f, 800.f, 5000.f, 0.4f);
		break;
	case EWalkGround::Stone:
		Burst(0.f, 0.001f, 0.022f, Loud * 0.8f, 700.f, 5200.f, 0.f);
		Burst(Roll, 0.003f, 0.05f, Loud * 0.4f, 1200.f, 6500.f, 0.45f);
		break;
	case EWalkGround::Wood:
		Burst(0.f, 0.001f, 0.03f, Loud * 0.8f, 180.f, 1500.f, 0.f);
		Burst(Roll, 0.002f, 0.03f, Loud * 0.4f, 260.f, 2200.f, 0.f);
		break;
	case EWalkGround::Mud:
		Burst(0.f, 0.02f, 0.13f, Loud * 0.8f, 180.f, 1300.f, 0.2f);
		Burst(Roll + 0.10f, 0.04f, 0.07f, Loud * 0.45f, 500.f, 2600.f, 0.5f);      // the boot comes loose again
		break;
	case EWalkGround::Leaves:
		Burst(0.f, 0.006f, 0.09f, Loud * 0.55f, 1100.f, 7500.f, 0.8f);
		Burst(Roll, 0.01f, 0.15f, Loud * 0.5f, 1500.f, 9000.f, 0.9f);
		break;
	default:
		Burst(0.f, 0.01f, 0.07f, Loud * 0.45f, 500.f, 3800.f, 0.3f);
		Burst(Roll, 0.02f, 0.12f, Loud * 0.35f, 1400.f, 6500.f, 0.5f);
		break;
	}
}

void FWalkSoundGen::Render(float* Out, int32 Frames)
{
	if (LastStep < 0) { LastStep = P.StepCount; LastLand = P.LandCount; }
	if (P.LandCount != LastLand)
	{
		LastLand = P.LandCount;
		LastStep = P.StepCount;
		const float Hard = FMath::Clamp(0.5f + 0.09f * P.LandSink, 0.f, 1.3f);
		Step(Hard);
		Thud = FMath::Max(Thud, 0.8f * Hard);
	}
	else if (P.StepCount != LastStep)
	{
		LastStep = P.StepCount;
		if (P.bSwimming)
		{
			Side = -Side;
			Burst(0.f, 0.12f, 0.35f, 0.30f, 300.f, 2600.f, 0.35f);
			Burst(0.18f, 0.05f, 0.22f, 0.16f, 900.f, 6000.f, 0.6f);
		}
		else Step(FMath::Lerp(0.35f, 0.8f, FMath::Clamp((P.StepSpeed - 1.f) / 5.5f, 0.f, 1.f)));
	}
	const float KFade = 1.f - FMath::Exp(-Dt / 0.05f), KPan = 1.f - FMath::Exp(-Dt / 0.01f);
	for (int32 i = 0; i < Frames; ++i)
	{
		FadeS += (P.Fade - FadeS) * KFade;
		Pan += (Side * 0.18f - Pan) * KPan;
		const float W = R.S11();
		// single crackles in the noise: leaves, grains of sand, drops
		if (R.F() < 700.f * Dt) GrainS = R.Range(0.5f, 2.2f);
		GrainS *= 1.f - FMath::Min(260.f * Dt, 1.f);
		float M = 0.f;
		for (FBurst& B : Bursts)
		{
			if (B.Gain <= 0.f) continue;
			if (B.Wait > 0.f) { B.Wait -= Dt; continue; }
			B.Time += Dt;
			const float Env = B.Time < B.Attack ? B.Time / B.Attack : FMath::Exp(-(B.Time - B.Attack) * 4.f / B.Length);
			if (B.Time > B.Attack + 2.f * B.Length) { B.Gain = 0.f; continue; }
			M += B.Hi.P(B.Lo.P(W * FMath::Lerp(1.f, GrainS, B.Grain))) * Env * B.Gain;
		}
		ThudPh += ThudHz * Dt;
		M += FMath::Sin(2.f * PI * ThudPh) * Thud * 0.5f;
		Thud *= 1.f - FMath::Min(28.f * Dt, 1.f);
		M = FMath::Clamp(M * 0.85f * FadeS * P.Volume, -3.f, 3.f);
		M = M * (27.f + M * M) / (27.f + 9.f * M * M) * 0.95f;
		Out[i * 2] = M * (1.f - Pan);
		Out[i * 2 + 1] = M * (1.f + Pan);
	}
}

UWalkSynth::UWalkSynth(const FObjectInitializer& ObjInit) : Super(ObjInit)
{
	bIsUISound = true;          // keeps rendering while the game is paused; the generator fades itself out
	bAllowSpatialization = false;
	bAutoActivate = false;
}

void UWalkSynth::SetParams(const FWalkSoundParams& In)
{
	FScopeLock L(&Lock);
	Pending = In;
}

bool UWalkSynth::Init(int32& SampleRate)
{
	NumChannels = 2;
	Gen = MakeUnique<FWalkSoundGen>(float(SampleRate));
	return true;
}

int32 UWalkSynth::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	if (!Gen) { FMemory::Memzero(OutAudio, NumSamples * sizeof(float)); return NumSamples; }
	{
		FScopeLock L(&Lock);
		Gen->P = Pending;
	}
	Gen->Render(OutAudio, NumSamples / 2);
	return NumSamples;
}
