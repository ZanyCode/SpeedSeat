#include "ToySound.h"

using namespace FlightAudio;

FToySoundGen::FToySoundGen(float InSampleRate) : Sr(InSampleRate), Dt(1.f / InSampleRate)
{
	for (int32 c = 0; c < 2; ++c) OutHp[c].Hp(90.f, 0.7f, Sr);
	KnockBp.Bp(900.f, 1.2f, Sr);
	TyreLp.Lp(700.f, 0.7f, Sr);
}

void FToySoundGen::UpdateBlock(float BlockDt)
{
	auto K = [&](float Tau) { return 1.f - FMath::Exp(-BlockDt / Tau); };
	RpmS += (P.Rpm - RpmS) * K(0.05f);
	LoadS += (P.Load - LoadS) * K(0.05f);
	IasS += (P.IasMs - IasS) * K(0.1f);
	DopS += (FMath::Clamp(P.Doppler, 0.7f, 1.4f) - DopS) * K(0.05f);
	DistS += (FMath::Max(P.bCockpit ? 0.3f : P.DistanceM, 0.3f) - DistS) * K(0.05f);
	PanS += (FMath::Clamp(P.bCockpit ? 0.f : P.Pan, -1.f, 1.f) * 0.6f - PanS) * K(0.05f);
	FadeS += (P.Fade - FadeS) * K(0.08f);
	RollS += ((P.bOnGround && !P.bWater ? FMath::Clamp(P.GroundSpeedMs / 8.f, 0.f, 1.f) : 0.f) - RollS) * K(0.04f);
	const float BladeHz = FMath::Max(RpmS / 60.f * 2.f * DopS, 5.f);
	PropLp.Lp(FMath::Clamp(BladeHz * (3.f + 3.f * LoadS), 300.f, 6000.f), 0.7f, Sr);
	HissBp.Bp(2200.f + 1500.f * LoadS, 0.6f, Sr);
	AirBp.Bp(500.f + 70.f * IasS, 0.6f, Sr);
	for (int32 c = 0; c < 2; ++c) Far[c].Lp(FMath::Clamp(16000.f * FMath::Exp(-DistS / 60.f), 900.f, 16000.f), 0.7f, Sr);
	if (LastImpact < 0) LastImpact = P.ImpactCount;
	if (P.ImpactCount != LastImpact)
	{
		// foam against wood: a dry, light knock
		LastImpact = P.ImpactCount;
		Knock = FMath::Clamp(0.35f + 0.16f * P.ImpactSpeed, 0.f, 1.f);
		KnockHz = R.Range(230.f, 360.f);
		KnockPh = 0.f;
	}
	if (LastTouchdown < 0) LastTouchdown = P.TouchdownCount;
	if (P.TouchdownCount != LastTouchdown) { LastTouchdown = P.TouchdownCount; Knock = FMath::Max(Knock, 0.3f); KnockHz = 170.f; KnockPh = 0.f; }
	if (LastClick < 0) LastClick = P.ClickCount;
	LastClick = P.ClickCount;
}

void FToySoundGen::Render(float* Out, int32 Frames)
{
	for (int32 Base = 0; Base < Frames; Base += 32)
	{
		const int32 N = FMath::Min(32, Frames - Base);
		UpdateBlock(N * Dt);
		const float Run = FMath::Clamp(RpmS / 2500.f, 0.f, 1.f);
		const float DistG = FMath::Clamp(1.1f / DistS, 0.f, 1.2f);
		const float PropG = (0.05f + 0.13f * LoadS) * Run * P.VolEngine * DistG;
		const float WhineG = (0.010f + 0.016f * LoadS) * Run * P.VolEngine * DistG;
		const float HissG = 0.10f * LoadS * Run * P.VolEngine * DistG;
		const float AirG = FMath::Clamp(FMath::Square(IasS / 14.f), 0.f, 1.2f) * 0.16f * P.VolEffects * DistG;
		const float BladeHz = RpmS / 60.f * 2.f * DopS, WhineHz = RpmS / 60.f * 7.f * DopS;      // 7 pole pairs
		const float PanA = (PanS + 1.f) * PI * 0.25f, GL = FMath::Cos(PanA) * 1.4142f, GR = FMath::Sin(PanA) * 1.4142f;
		for (int32 i = 0; i < N; ++i)
		{
			const float W = R.S11(), Nz = Pink.P(W);
			PropPh += BladeHz * (1.f + 0.012f * Nz) * Dt;
			PropPh -= FMath::FloorToFloat(PropPh);
			GearPh += WhineHz * Dt;
			GearPh -= FMath::FloorToFloat(GearPh);
			// blade slaps: a rounded saw with odd extra weight, softened by the low-pass
			const float Buzz = PropLp.P((PropPh * 2.f - 1.f) + 0.5f * FMath::Sin(2.f * PI * PropPh) + 0.25f * Nz);
			const float Whine = FMath::Sin(2.f * PI * GearPh) + 0.35f * FMath::Sin(4.f * PI * GearPh);
			float M = Buzz * PropG + Whine * WhineG + HissBp.P(W) * HissG * (0.6f + 0.4f * PropPh) + AirBp.P(Nz) * AirG;
			KnockPh += KnockHz * Dt;
			M += (FMath::Sin(2.f * PI * KnockPh) * 0.55f + KnockBp.P(W) * 0.9f) * Knock * Knock * 0.5f * P.VolEffects * DistG;
			Knock *= 1.f - 22.f * Dt;
			M += TyreLp.P(Nz) * RollS * 0.10f * P.VolEffects * DistG;
			const float Y[2] = { M * GL, M * GR };
			for (int32 c = 0; c < 2; ++c)
			{
				float X = FMath::Clamp(OutHp[c].P(Far[c].P(Y[c])) * FadeS * P.VolMaster * 1.5f, -3.f, 3.f);
				Out[(Base + i) * 2 + c] = X * (27.f + X * X) / (27.f + 9.f * X * X) * 0.95f;
			}
		}
	}
}
