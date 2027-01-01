#include "HeliSound.h"

using namespace FlightAudio;

namespace
{
	constexpr float HeliBladeHz = 19.3f;      // four blades, 289 turns a minute
	constexpr float HeliTailHz = 93.8f;
	float HeliWrap(float X) { return X >= 1.f ? X - 1.f : X; }
}

FHeliSoundGen::FHeliSoundGen(float InSampleRate) : Sr(InSampleRate), Dt(1.f / InSampleRate)
{
	for (int32 c = 0; c < 2; ++c) OutHp[c].Hp(42.f, 0.7f, Sr);      // the 19 Hz themselves only push small speakers about; one hears them as a rhythm
	BeatLp.Lp(210.f, 0.8f, Sr);
	DownLp.Lp(520.f, 0.6f, Sr);
	JetBp.Bp(2400.f, 0.6f, Sr);
	WindLo.Lp(240.f, 0.7f, Sr);
}

void FHeliSoundGen::UpdateBlock(float BlockDt)
{
	auto K = [&](float Tau) { return 1.f - FMath::Exp(-BlockDt / Tau); };
	RotS += ((P.bCrashed ? 0.f : FMath::Clamp(P.Rpm * 0.01f, 0.f, 1.2f)) - RotS) * K(P.bCrashed ? 0.25f : 0.1f);
	TurbS += ((P.bCrashed ? 0.f : FMath::Clamp(0.45f + 0.35f * P.Rpm * 0.01f + 0.2f * P.Load, 0.f, 1.f)) - TurbS) * K(0.7f);
	LoadS += (FMath::Clamp(P.Load, 0.f, 1.2f) - LoadS) * K(0.12f);
	IasS += (P.IasMs - IasS) * K(0.2f);
	DopS += (FMath::Clamp(P.Doppler, 0.5f, 2.f) - DopS) * K(0.05f);
	DistS += (FMath::Max(P.DistanceM, 1.f) - DistS) * K(0.05f);
	PanS += (FMath::Clamp(P.Pan, -1.f, 1.f) - PanS) * K(0.05f);
	AspS += (FMath::Clamp(P.AspectCos, -1.f, 1.f) - AspS) * K(0.08f);
	FadeS += (P.Fade - FadeS) * K(0.08f);
	CockpitS += ((P.bCockpit ? 1.f : 0.f) - CockpitS) * K(0.03f);
	TailS += ((P.StallWarning > 0.5f ? 0.f : 1.f) - TailS) * K(0.15f);
	RollS += ((P.bOnGround && !P.bWater && !P.bCrashed ? FMath::Clamp(P.GroundSpeedMs / 30.f, 0.f, 1.f) : 0.f) - RollS) * K(0.05f);
	FlutT -= BlockDt;
	if (FlutT <= 0.f) { FlutT = R.Range(0.08f, 0.3f); Flut = R.S11(); }
	SlapBp.Bp((330.f + 2.2f * IasS) * DopS, 0.7f, Sr);
	WindBp.Bp(420.f + 7.f * IasS, 0.5f, Sr);
	TyreLp.Lp(90.f + 6.f * P.GroundSpeedMs, 0.7f, Sr);
	for (int32 c = 0; c < 2; ++c)
	{
		CabLp[c].Lp(FMath::Lerp(17000.f, 2100.f, CockpitS), 0.6f, Sr);
		AirLp[c].Lp(FMath::Lerp(FMath::Clamp(17000.f * FMath::Exp(-DistS / 550.f) + 380.f, 380.f, 17000.f), 17000.f, CockpitS), 0.6f, Sr);
	}
	if (LastTouchdown < 0) LastTouchdown = P.TouchdownCount;
	if (P.TouchdownCount != LastTouchdown) { LastTouchdown = P.TouchdownCount; Thump = FMath::Clamp(0.2f + 0.2f * P.TouchdownSink, 0.f, 1.1f); ThumpPh = 0.f; }
	if (LastImpact < 0) LastImpact = P.ImpactCount;
	if (P.ImpactCount != LastImpact) { LastImpact = P.ImpactCount; Bang = FMath::Clamp(0.4f + 0.06f * P.ImpactSpeed, 0.f, 1.2f); ThumpPh = 0.f; Thump = FMath::Max(Thump, Bang * 0.7f); }
	if (P.bCrashed && !bLastCrashed) CrashT = 0.f;
	bLastCrashed = P.bCrashed;
}

void FHeliSoundGen::Render(float* Out, int32 Frames)
{
	for (int32 Base = 0; Base < Frames; Base += 32)
	{
		const int32 N = FMath::Min(32, Frames - Base);
		UpdateBlock(N * Dt);
		const float Ext = 1.f - CockpitS, Eng = P.VolEngine, Fx = P.VolEffects;
		const float DistG = FMath::Lerp(FMath::Clamp(42.f / DistS, 0.f, 1.2f), 0.62f, CockpitS);
		// the beat carries furthest; from ahead it slaps, from behind it is a hum
		const float BeatG = FMath::Lerp(FMath::Clamp(FMath::Sqrt(42.f / DistS), 0.f, 1.15f), 0.75f, CockpitS) * FMath::Square(FMath::Min(RotS, 1.f)) * Eng;
		const float Fast = FMath::Clamp((IasS - 20.f) / 55.f, 0.f, 1.f);
		const float Slap = (0.22f + 0.4f * LoadS + 0.45f * Fast) * FMath::Lerp(FMath::Clamp(0.75f + 0.5f * AspS, 0.25f, 1.25f), 0.45f, CockpitS);
		const float Near = FMath::Lerp(FMath::Clamp(30.f / DistS, 0.f, 1.f), 1.f, CockpitS);
		const float WindG = FMath::Clamp(FMath::Square(IasS / 75.f), 0.f, 1.4f) * (0.20f * CockpitS + 0.03f * Ext) * Fx;
		const float TurbG = (0.006f + 0.008f * LoadS) * TurbS * Eng * DistG;
		const float HissG = (0.02f + 0.035f * LoadS) * TurbS * Eng * DistG * (0.3f + 0.7f * Ext);
		const float GearG = (0.016f + 0.016f * LoadS) * FMath::Min(RotS, 1.f) * Eng * DistG * (0.25f + 0.75f * CockpitS);
		const float TailG = 0.045f * RotS * TailS * Eng * DistG * (0.3f + 0.7f * Ext);
		const float DownG = (0.05f + 0.10f * LoadS) * RotS * Eng * DistG;
		const float PanA = (PanS * Ext + 1.f) * PI * 0.25f;
		const float GL = FMath::Cos(PanA) * 1.4142f, GR = FMath::Sin(PanA) * 1.4142f;
		const float Alarm = P.StallWarning > 0.5f && !P.bCrashed ? CockpitS * 0.05f * Fx : 0.f;
		for (int32 i = 0; i < N; ++i)
		{
			const float WL = R.S11(), WR = R.S11(), NL = PinkL.P(WL), NR = PinkR.P(WR), NC = (NL + NR) * 0.5f;
			Brown += (WL - Brown) * 0.012f;
			// one blade after the other, each a little different
			BladePh += HeliBladeHz * RotS * DopS * Dt;
			if (BladePh >= 1.f) { BladePh -= 1.f; Blade = R.Range(0.88f, 1.08f); }
			const float A = 2.f * PI * BladePh, Puls = FMath::Exp(-7.f * BladePh) * FMath::Min(BladePh * 40.f, 1.f) * Blade;
			// pressure: fundamental that one feels, the push of the blade, its slap
			const float Beat = BeatLp.P(0.12f * FMath::Sin(A) + 0.12f * FMath::Sin(2.f * A + 0.6f) + 1.1f * Puls * FMath::Sin(2.f * PI * 5.2f * BladePh)) * (0.55f + 0.45f * LoadS);
			const float Sl = SlapBp.P(NC * 2.2f + 0.8f * FMath::Sin(2.f * PI * 11.f * BladePh)) * Puls * Slap;
			const float Down = DownLp.P(NC) * (0.45f + 0.9f * Puls) * DownG * 2.2f;
			TailPh = HeliWrap(TailPh + HeliTailHz * RotS * DopS * Dt);
			const float T = 2.f * PI * TailPh, Tail = (FMath::Sin(T) + 0.6f * FMath::Sin(2.f * T) + 0.4f * FMath::Sin(3.f * T + 1.f) + 0.2f * FMath::Sin(5.f * T)) * TailG;
			// turbines and gears: soft partials, a little apart
			static const float TurbHz[3] = { 3050.f, 3078.f, 5230.f }, TurbAmp[3] = { 1.f, 0.9f, 0.45f }, GearHz[2] = { 612.f, 1318.f };
			float Wh = 0.f;
			for (int32 k = 0; k < 3; ++k) { Turb[k] = HeliWrap(Turb[k] + TurbHz[k] * (0.35f + 0.65f * TurbS) * DopS * Dt); Wh += FMath::Sin(2.f * PI * Turb[k]) * TurbAmp[k]; }
			float Gw = 0.f;
			for (int32 k = 0; k < 2; ++k) { GearPh[k] = HeliWrap(GearPh[k] + GearHz[k] * RotS * DopS * Dt); Gw += FMath::Sin(2.f * PI * GearPh[k]) * (k ? 0.5f : 1.f); }
			const float Nw = PinkW.P(R.S11());
			const float Wind = (WindBp.P(Nw) * 1.5f + WindLo.P(Nw) * 0.8f) * WindG * (1.f + 0.15f * Flut);
			const float Tyre = TyreLp.P(Nw) * RollS * 0.4f * Fx * Near;
			float Ev = 0.f;
			ThumpPh += 44.f * Dt;
			Ev += (FMath::Sin(2.f * PI * ThumpPh) * 0.8f + Brown * 3.f) * Thump * 0.5f;
			Thump *= 0.99975f;
			Ev += (0.5f * NL + 0.25f * FMath::Sin(2.f * PI * ThumpPh * 9.7f)) * Bang * 0.5f;
			Bang *= 0.9997f;
			if (CrashT < 6.f) { Ev += (Brown * 10.f + 0.35f * NL) * FMath::Exp(-CrashT * 1.3f) * FMath::Min(CrashT * 200.f, 1.f) * 1.4f; CrashT += Dt; }
			if (Alarm > 0.f)
			{
				AlarmT = HeliWrap(AlarmT + 2.6f * Dt);
				AlarmPh = HeliWrap(AlarmPh + (AlarmT < 0.5f ? 880.f : 660.f) * Dt);
				Ev += FMath::Sin(2.f * PI * AlarmPh) * Alarm / FMath::Max(Fx, 0.01f);
			}
			const float Mid = (Beat * 0.85f + Sl * 2.6f) * BeatG + Down * 2.f + Tail + Wh * TurbG * (1.f + 0.2f * NL) + JetBp.P(WL - WR) * HissG + Gw * GearG + Wind + Tyre + Ev * Fx * Near;
			const float Width = (NL - NR) * DownG * 0.25f * (0.5f + Puls);
			const float Y[2] = { (Mid + Width) * GL, (Mid - Width) * GR };
			for (int32 c = 0; c < 2; ++c)
			{
				const float X = FMath::Clamp(OutHp[c].P(AirLp[c].P(CabLp[c].P(Y[c]))) * FadeS * P.VolMaster, -3.f, 3.f);
				Out[(Base + i) * 2 + c] = X * (27.f + X * X) / (27.f + 9.f * X * X) * 0.95f;
			}
		}
	}
}
