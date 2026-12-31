#include "RcSound.h"

using namespace FlightAudio;

FRcSoundGen::FRcSoundGen(float InSampleRate) : Sr(InSampleRate), Dt(1.f / InSampleRate)
{
	for (int32 c = 0; c < 2; ++c) OutHp[c].Hp(110.f, 0.7f, Sr);
	KnockBp.Bp(1100.f, 1.1f, Sr);
	RattleBp.Bp(2600.f, 2.f, Sr);
	SlideBp.Bp(1300.f, 0.6f, Sr);
	SquealBp.Bp(1650.f, 7.f, Sr);
}

void FRcSoundGen::UpdateBlock(float BlockDt)
{
	auto K = [&](float Tau) { return 1.f - FMath::Exp(-BlockDt / Tau); };
	RpmS += (FMath::Abs(P.Rpm) - RpmS) * K(0.03f);
	LoadS += (P.Load - LoadS) * K(0.04f);
	SpeedS += (P.GroundSpeedMs - SpeedS) * K(0.05f);
	SlipS += (FMath::Clamp(P.Slip, 0.f, 1.f) - SlipS) * K(0.04f);
	RollS += ((P.bOnGround ? FMath::Clamp(P.GroundSpeedMs / 10.f, 0.f, 1.2f) : 0.f) - RollS) * K(0.03f);
	HardS += ((P.bRunway ? 1.f : 0.f) - HardS) * K(0.06f);
	DopS += (FMath::Clamp(P.Doppler, 0.7f, 1.4f) - DopS) * K(0.05f);
	DistS += (FMath::Max(P.bCockpit ? 0.35f : P.DistanceM, 0.35f) - DistS) * K(0.05f);
	PanS += (FMath::Clamp(P.bCockpit ? 0.f : P.Pan, -1.f, 1.f) * 0.6f - PanS) * K(0.05f);
	FadeS += (P.Fade - FadeS) * K(0.08f);
	const float MotorHz = RpmS / 60.f * 2.f * DopS;      // four poles
	MotorLp.Lp(FMath::Clamp(MotorHz * (3.5f + 3.f * LoadS), 500.f, 9000.f), 0.7f, Sr);
	GearBp.Bp(FMath::Clamp(MotorHz * 4.f, 600.f, 7000.f), 1.2f, Sr);
	RollBp.Bp(FMath::Lerp(420.f, 900.f, HardS) + 45.f * SpeedS, 0.6f, Sr);
	for (int32 c = 0; c < 2; ++c) Far[c].Lp(FMath::Clamp(16000.f * FMath::Exp(-DistS / 60.f), 900.f, 16000.f), 0.7f, Sr);
	if (LastImpact < 0) LastImpact = P.ImpactCount;
	if (P.ImpactCount != LastImpact)
	{
		LastImpact = P.ImpactCount;
		Knock = FMath::Clamp(0.3f + 0.14f * P.ImpactSpeed, 0.f, 1.f);
		KnockHz = R.Range(260.f, 420.f);
		KnockPh = 0.f;
		Rattle = 0.7f;
	}
	if (LastTouchdown < 0) LastTouchdown = P.TouchdownCount;
	if (P.TouchdownCount != LastTouchdown)
	{
		// the springs go through, the chassis slaps the ground
		LastTouchdown = P.TouchdownCount;
		Knock = FMath::Max(Knock, FMath::Clamp(0.15f + 0.10f * P.TouchdownSink, 0.f, 0.8f));
		KnockHz = R.Range(150.f, 190.f);
		KnockPh = 0.f;
		Rattle = FMath::Max(Rattle, FMath::Clamp(0.12f * P.TouchdownSink, 0.f, 0.8f));
	}
}

void FRcSoundGen::Render(float* Out, int32 Frames)
{
	for (int32 Base = 0; Base < Frames; Base += 32)
	{
		const int32 N = FMath::Min(32, Frames - Base);
		UpdateBlock(N * Dt);
		const float Run = FMath::Clamp(RpmS / 1500.f, 0.f, 1.f), DistG = FMath::Clamp(1.3f / DistS, 0.f, 1.2f);
		const float Eng = P.VolEngine * DistG, Fx = P.VolEffects * DistG;
		const float MotorG = (0.045f + 0.085f * LoadS) * Run * Eng, GearG = (0.10f + 0.14f * LoadS) * Run * Eng;
		const float RollG = RollS * FMath::Lerp(0.34f, 0.20f, HardS) * Fx, SlideG = SlipS * FMath::Clamp(SpeedS / 3.f, 0.f, 1.f) * (P.bOnGround ? 1.f : 0.f) * Fx;
		const float MotorHz = RpmS / 60.f * 2.f * DopS, StudHz = SpeedS / 0.283f * 30.f * DopS;      // 30 studs around the tyre
		const float PanA = (PanS + 1.f) * PI * 0.25f, GL = FMath::Cos(PanA) * 1.4142f, GR = FMath::Sin(PanA) * 1.4142f;
		for (int32 i = 0; i < N; ++i)
		{
			const float W = R.S11(), Nz = Pink.P(W);
			auto Turn = [](float& Ph, float Step) { Ph += Step; Ph -= FMath::FloorToFloat(Ph); };
			Turn(TurnPh, MotorHz * 0.25f * Dt);
			const float Wobble = 1.f + 0.004f * FMath::Sin(2.f * PI * TurnPh) + 0.003f * Nz;
			Turn(MotorPh, MotorHz * Wobble * Dt);
			Turn(GearPh, MotorHz * 3.37f * Wobble * Dt);
			Turn(StudPh, StudHz * Dt);
			const float Hum = FMath::Sin(2.f * PI * MotorPh) + 0.55f * FMath::Sin(4.f * PI * MotorPh + 0.7f) + 0.30f * FMath::Sin(12.f * PI * MotorPh);
			// teeth in mesh: a saw with noise, brighter under load
			const float Teeth = (GearPh * 2.f - 1.f) * (0.75f + 0.25f * FMath::Sin(2.f * PI * TurnPh)) + 0.5f * Nz;
			float M = MotorLp.P(Hum) * MotorG + GearBp.P(Teeth) * GearG;
			M += RollBp.P(Nz) * (1.f + 0.5f * FMath::Sin(2.f * PI * StudPh)) * RollG;
			M += (SlideBp.P(Nz) * 0.45f * (1.f - HardS) + SquealBp.P(W) * 0.35f * HardS) * SlideG;
			KnockPh += KnockHz * Dt;
			M += (FMath::Sin(2.f * PI * KnockPh) * 0.55f + KnockBp.P(W) * 0.9f) * Knock * Knock * 0.5f * Fx;
			Knock *= 1.f - 24.f * Dt;
			M += RattleBp.P(W) * Rattle * Rattle * 0.25f * Fx;
			Rattle *= 1.f - 14.f * Dt;
			const float Y[2] = { M * GL, M * GR };
			for (int32 c = 0; c < 2; ++c)
			{
				const float X = FMath::Clamp(OutHp[c].P(Far[c].P(Y[c])) * FadeS * P.VolMaster * 0.9f, -3.f, 3.f);
				Out[(Base + i) * 2 + c] = X * (27.f + X * X) / (27.f + 9.f * X * X) * 0.95f;
			}
		}
	}
}
