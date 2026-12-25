#include "JeepSound.h"

using namespace FlightAudio;

FJeepSoundGen::FJeepSoundGen(float InSampleRate) : Sr(InSampleRate), Dt(1.f / InSampleRate)
{
	ExLow.Bp(92.f, 1.6f, Sr);
	ExMid.Bp(215.f, 2.2f, Sr);
	ExHigh.Bp(560.f, 1.4f, Sr);
	IntakeBp.Bp(330.f, 1.2f, Sr);
	StoneHp.Hp(1400.f, 0.7f, Sr);
	SlideBp.Bp(850.f, 0.6f, Sr);
	SquealBp.Bp(980.f, 9.f, Sr);
	WaterBp.Bp(1100.f, 0.5f, Sr);
	RattleBp.Bp(1700.f, 3.f, Sr);
	CrashBp.Bp(420.f, 0.7f, Sr);
	HornLp.Lp(2400.f, 0.8f, Sr);
	OutHp.Hp(28.f, 0.7f, Sr);
}

void FJeepSoundGen::UpdateBlock(float BlockDt)
{
	auto K = [&](float Tau) { return 1.f - FMath::Exp(-BlockDt / Tau); };
	RpmS += (FMath::Max(P.Rpm, 300.f) - RpmS) * K(0.04f);
	LoadS += (P.Load - LoadS) * K(0.06f);
	SpeedS += (P.GroundSpeedMs - SpeedS) * K(0.08f);
	SlipS += (J.Slip - SlipS) * K(0.05f);
	DownS += ((J.bWheelsDown ? 1.f : 0.f) - DownS) * K(0.03f);
	HornS += ((J.bHorn ? 1.f : 0.f) - HornS) * K(0.012f);
	WaterS += (FMath::Clamp(J.Water, 0.f, 1.f) - WaterS) * K(0.1f);
	LooseS += ((J.bLoose ? 1.f : 0.f) - LooseS) * K(0.08f);
	DopS += (FMath::Clamp(P.Doppler, 0.7f, 1.4f) - DopS) * K(0.05f);
	DistS += (FMath::Max(P.DistanceM, 1.f) - DistS) * K(0.05f);
	PanS += (FMath::Clamp(P.Pan, -1.f, 1.f) - PanS) * K(0.05f);
	FadeS += (P.Fade - FadeS) * K(0.08f);
	CockpitS += ((P.bCockpit ? 1.f : 0.f) - CockpitS) * K(0.05f);

	ExLp.Lp(700.f + 2600.f * LoadS + 0.35f * RpmS, 0.7f, Sr);
	RollLp.Lp(110.f + 9.f * SpeedS, 0.7f, Sr);
	RollBp.Bp(380.f + 14.f * SpeedS, 0.6f, Sr);
	WindBp.Bp(330.f + 12.f * SpeedS, 0.6f, Sr);
	AirLp.Lp(FMath::Lerp(FMath::Clamp(16000.f * FMath::Exp(-DistS / 250.f) + 500.f, 500.f, 16000.f), 16000.f, CockpitS), 0.6f, Sr);
	PulseDecay = FMath::Exp(-Dt / (0.0016f + 0.6f / FMath::Max(RpmS, 300.f)));

	if (LastTouchdown < 0) LastTouchdown = P.TouchdownCount;
	if (P.TouchdownCount != LastTouchdown)
	{
		LastTouchdown = P.TouchdownCount;
		Thump = FMath::Clamp(0.25f + 0.16f * P.TouchdownSink, 0.f, 1.2f);
		ThumpPh = 0.f;
		Rattle = FMath::Clamp(0.2f + 0.1f * P.TouchdownSink, 0.f, 0.8f);
	}
	if (LastImpact < 0) LastImpact = P.ImpactCount;
	if (P.ImpactCount != LastImpact)
	{
		LastImpact = P.ImpactCount;
		Crash = FMath::Clamp(0.15f + 0.10f * P.ImpactSpeed, 0.f, 1.2f);
		Rattle = FMath::Max(Rattle, 0.4f);
	}
	if (LastClick < 0) LastClick = P.ClickCount;
	if (P.ClickCount != LastClick) { LastClick = P.ClickCount; Rattle = FMath::Max(Rattle, 0.15f); }
}

void FJeepSoundGen::Render(float* Out, int32 Frames)
{
	for (int32 Base = 0; Base < Frames; Base += 32)
	{
		const int32 N = FMath::Min(32, Frames - Base);
		UpdateBlock(N * Dt);
		const float Ext = 1.f - CockpitS, Eng = P.VolEngine, Fx = P.VolEffects;
		const float Near = FMath::Lerp(FMath::Clamp(9.f / DistS, 0.f, 1.2f), 0.85f, CockpitS);
		const float Revs = FMath::Clamp((RpmS - 700.f) / 4500.f, 0.f, 1.2f);
		const float Fire = RpmS / 60.f * 3.f * DopS;      // six cylinders, four strokes
		const float EngG = (0.34f + 0.42f * LoadS + 0.20f * Revs) * Eng * Near;
		const float IntakeG = (0.05f + 0.35f * LoadS) * Revs * Eng * Near;
		const float Roll = FMath::Clamp(SpeedS / 25.f, 0.f, 1.3f) * DownS;
		const float RollG = Roll * Fx * Near, StoneProb = 260.f * Roll * LooseS * Dt;
		const float WindG = FMath::Square(FMath::Clamp(SpeedS / 38.f, 0.f, 1.1f)) * (0.55f * CockpitS + 0.08f * Ext) * Fx;
		const float SlideG = SlipS * DownS * Fx * Near;
		const float WaterG = WaterS * FMath::Clamp(SpeedS / 6.f, 0.f, 1.f) * Fx * Near;
		const float PanA = (PanS * Ext + 1.f) * PI * 0.25f;
		const float GL = FMath::Cos(PanA) * 1.4142f, GR = FMath::Sin(PanA) * 1.4142f;
		for (int32 i = 0; i < N; ++i)
		{
			const float W = R.S11(), W2 = R.S11(), Pa = PinkA.P(W), Pb = PinkB.P(W2);
			Brown += (W - Brown) * 0.01f;
			// one pulse per firing, every cylinder a little different, so it never sounds like an organ pipe
			FirePh += Fire * Dt;
			if (FirePh >= 1.f)
			{
				FirePh -= 1.f;
				Cylinder = (Cylinder + 1) % 6;
				Pulse += CylGain[Cylinder] * (1.f + 0.16f * R.S11() * (1.3f - LoadS));
			}
			Pulse *= PulseDecay;
			const float Px = ExLp.P(Pulse * (1.f + 0.25f * W * LoadS) - 0.35f);
			float Y = (ExLow.P(Px) * 1.9f + ExMid.P(Px) * (0.8f + 0.6f * LoadS) + ExHigh.P(Px) * (0.25f + 0.75f * LoadS) * (0.3f + Revs)) * EngG;
			Y += IntakeBp.P(Pa * (0.4f + Pulse)) * IntakeG;
			// tyres: rumble and stones on earth, a hum on tarmac
			const float Ground = RollLp.P(Brown * 13.f + Pa * 0.5f) * FMath::Lerp(0.35f, 0.75f, LooseS) + RollBp.P(Pb) * FMath::Lerp(0.30f, 0.22f, LooseS);
			if (R.F() < StoneProb) Pebble = R.Range(-1.f, 1.f);
			Pebble *= 0.965f;
			Y += Ground * RollG + StoneHp.P(Pebble) * 0.10f * RollG;
			Y += (SlideBp.P(Pa) * 1.3f * LooseS + SquealBp.P(W) * 1.1f * (1.f - LooseS)) * SlideG * 0.6f;
			Y += WaterBp.P(Pb) * WaterG * 1.2f + WindBp.P(Pb) * WindG * 1.3f;
			ThumpPh += 52.f * Dt;
			Y += (FMath::Sin(2.f * PI * ThumpPh) * 0.8f + Brown * 5.f) * Thump * 0.6f * Fx * Near;
			Thump *= 0.99972f;
			Y += RattleBp.P(W * Rattle) * 0.5f * Fx * Near;
			Rattle *= 0.99984f;
			Y += CrashBp.P(W2 * Crash) * 1.4f * Fx * Near;
			Crash *= 0.99978f;
			// two-tone horn
			HornA = FMath::Fmod(HornA + 392.f * DopS * Dt, 1.f);
			HornB = FMath::Fmod(HornB + 494.f * DopS * Dt, 1.f);
			Y += HornLp.P((HornA < 0.5f ? 1.f : -1.f) + (HornB < 0.5f ? 1.f : -1.f)) * 0.13f * HornS * Fx * Near;

			float X = OutHp.P(AirLp.P(Y)) * FadeS * P.VolMaster * 0.8f;
			X = FMath::Clamp(X, -3.f, 3.f);
			X = X * (27.f + X * X) / (27.f + 9.f * X * X) * 0.95f;
			Out[(Base + i) * 2] = X * GL * 0.75f;
			Out[(Base + i) * 2 + 1] = X * GR * 0.75f;
		}
	}
}

UJeepSynth::UJeepSynth(const FObjectInitializer& ObjInit) : Super(ObjInit)
{
	bIsUISound = true;          // keeps rendering while the game is paused; the generator fades itself out
	bAllowSpatialization = false;
	bAutoActivate = false;
}

void UJeepSynth::SetParams(const FAircraftSoundParams& In, const FJeepSoundParams& Jeep)
{
	FScopeLock L(&Lock);
	Pending = In;
	PendingJeep = Jeep;
}

bool UJeepSynth::Init(int32& SampleRate)
{
	NumChannels = 2;
	Gen = MakeUnique<FJeepSoundGen>(float(SampleRate));
	return true;
}

int32 UJeepSynth::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	if (!Gen) { FMemory::Memzero(OutAudio, NumSamples * sizeof(float)); return NumSamples; }
	{
		FScopeLock L(&Lock);
		Gen->P = Pending;
		Gen->J = PendingJeep;
	}
	Gen->Render(OutAudio, NumSamples / 2);
	return NumSamples;
}
