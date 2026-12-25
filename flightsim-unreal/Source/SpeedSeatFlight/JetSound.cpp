#include "JetSound.h"

using namespace FlightAudio;

FJetSoundGen::FJetSoundGen(float InSampleRate) : Sr(InSampleRate), Dt(1.f / InSampleRate)
{
	for (int32 c = 0; c < 2; ++c)
	{
		RumbleLp[c].Lp(95.f, 0.8f, Sr);
		OutHp[c].Hp(26.f, 0.7f, Sr);
	}
	HissBp.Bp(3800.f, 0.7f, Sr);
	WindLo.Lp(240.f, 0.7f, Sr);
	DirtyBp.Bp(210.f, 0.8f, Sr);
	BufLp.Lp(60.f, 0.8f, Sr);
	CrackHp.Hp(700.f, 0.7f, Sr);
	ScreechBp.Bp(1900.f, 2.f, Sr);
}

void FJetSoundGen::UpdateBlock(float BlockDt)
{
	auto K = [&](float Tau) { return 1.f - FMath::Exp(-BlockDt / Tau); };
	RunS += ((P.bCrashed ? 0.f : 1.f) - RunS) * K(0.5f);
	SpoolS += (J.Spool - SpoolS) * K(0.15f);
	AbS += (J.Afterburner - AbS) * K(0.10f);
	IasS += (P.IasMs - IasS) * K(0.2f);
	DopS += (FMath::Clamp(P.Doppler, 0.5f, 2.f) - DopS) * K(0.05f);
	DistS += (FMath::Max(P.DistanceM, 1.f) - DistS) * K(0.05f);
	PanS += (FMath::Clamp(P.Pan, -1.f, 1.f) - PanS) * K(0.05f);
	AspS += (FMath::Clamp(P.AspectCos, -1.f, 1.f) - AspS) * K(0.08f);
	FadeS += (P.Fade - FadeS) * K(0.08f);
	CockpitS += ((P.bCockpit ? 1.f : 0.f) - CockpitS) * K(0.03f);
	BrakeS += (J.Airbrake - BrakeS) * K(0.1f);
	const float GearRate = FMath::Abs(J.Gear - LastGear) / FMath::Max(BlockDt, 1e-5f);
	const bool bMoves = J.Gear > 0.001f && J.Gear < 0.999f;
	if (GearRate > 0.f && !bMoves) { Clunk = 1.f; ClunkPh = 0.f; }      // up-lock / down-lock
	LastGear = J.Gear;
	GearMoveS += ((bMoves ? 1.f : 0.f) - GearMoveS) * K(0.08f);
	GearS += (J.Gear - GearS) * K(0.1f);
	BuffetS += ((P.bOnGround ? 0.f : P.StallWarning) - BuffetS) * K(0.15f);
	RollS += ((P.bOnGround && !P.bWater && !P.bCrashed ? FMath::Clamp(P.GroundSpeedMs / 60.f, 0.f, 1.2f) : 0.f) - RollS) * K(0.05f);
	FlutT -= BlockDt;
	if (FlutT <= 0.f) { FlutT = R.Range(0.05f, 0.22f); Flut = R.S11(); }

	const float Thr = FMath::Pow(SpoolS, 1.5f);
	// roar: idle is a dull hush around 250 Hz, full thrust opens up; distance and the cabin take the top away
	for (int32 c = 0; c < 2; ++c)
	{
		RoarLp[c].Lp((260.f + 1500.f * Thr + 900.f * AbS) * DopS, 0.6f, Sr);
		RoarBody[c].Peak((120.f + 90.f * Thr) * DopS, 0.8f, 5.f, Sr);
		CabLp[c].Lp(FMath::Lerp(17000.f, 2600.f, CockpitS), 0.6f, Sr);
		AirLp[c].Lp(FMath::Lerp(FMath::Clamp(17000.f * FMath::Exp(-DistS / 650.f) + 500.f, 500.f, 17000.f), 17000.f, CockpitS), 0.6f, Sr);
	}
	WindBp.Bp(500.f + 5.f * IasS, 0.5f, Sr);
	TyreLp.Lp(80.f + 5.f * P.GroundSpeedMs, 0.7f, Sr);

	if (LastTouchdown < 0) LastTouchdown = P.TouchdownCount;
	if (P.TouchdownCount != LastTouchdown)
	{
		LastTouchdown = P.TouchdownCount;
		Thump = FMath::Clamp(0.35f + 0.25f * P.TouchdownSink, 0.f, 1.1f);
		ThumpPh = 0.f;
		Screech = P.bRunway && P.GroundSpeedMs > 20.f ? FMath::Clamp(0.4f + 0.15f * P.TouchdownSink, 0.f, 0.9f) : 0.f;
	}
	if (LastClick < 0) LastClick = P.ClickCount;
	if (P.ClickCount != LastClick) { LastClick = P.ClickCount; Clunk = FMath::Max(Clunk, 0.3f); }
	if (P.bCrashed && !bLastCrashed) CrashT = 0.f;
	bLastCrashed = P.bCrashed;
}

void FJetSoundGen::Render(float* Out, int32 Frames)
{
	for (int32 Base = 0; Base < Frames; Base += 32)
	{
		const int32 N = FMath::Min(32, Frames - Base);
		UpdateBlock(N * Dt);
		const float Ext = 1.f - CockpitS;
		const float Thr = FMath::Pow(SpoolS, 1.5f);
		const float Eng = P.VolEngine * RunS, Fx = P.VolEffects;
		// outside: the exhaust is loudest behind and to the side, the intake whine is heard from ahead
		const float Behind = FMath::Lerp(1.f - 0.45f * AspS, 1.f, CockpitS);
		const float Ahead = FMath::Lerp(FMath::Clamp(0.55f + 0.75f * AspS, 0.12f, 1.3f), 0.45f, CockpitS);
		const float DistG = FMath::Lerp(FMath::Clamp(45.f / DistS, 0.f, 1.25f), 0.62f, CockpitS);
		const float RoarG = (0.08f + 0.32f * Thr + 0.16f * AbS) * Eng * Behind * DistG * (1.f + 0.10f * Flut);
		const float RumG = (0.05f * Thr + 0.55f * AbS) * Eng * Behind * DistG;
		const float WhineG = (0.010f + 0.012f * SpoolS) * Eng * Ahead * DistG * (1.f - 0.5f * AbS);
		const float HissG = (0.020f + 0.045f * Thr) * Eng * DistG * (0.25f + 0.75f * Ext);
		const float Q = FMath::Clamp(FMath::Square(IasS / 220.f), 0.f, 1.6f);
		const float WindG = Q * (0.34f * CockpitS + 0.05f * Ext) * Fx;
		const float DirtyG = FMath::Clamp(FMath::Square(IasS / 120.f), 0.f, 1.8f) * (0.10f * GearS + 0.28f * BrakeS) * FMath::Lerp(0.4f, 1.f, CockpitS) * Fx;
		const float FanHz = (900.f + 1250.f * SpoolS) * DopS;
		const float PanA = (PanS * Ext + 1.f) * PI * 0.25f;
		const float GL = FMath::Cos(PanA) * 1.4142f, GR = FMath::Sin(PanA) * 1.4142f;
		const float Near = FMath::Lerp(FMath::Clamp(30.f / DistS, 0.f, 1.f), 1.f, CockpitS);
		const float CrProb = 380.f * AbS * AbS * Dt;

		for (int32 i = 0; i < N; ++i)
		{
			const float WL = R.S11(), WR = R.S11();
			const float NL = PinkL.P(WL), NR = PinkR.P(WR);
			BrownL += (WL - BrownL) * 0.012f;
			BrownR += (WR - BrownR) * 0.012f;
			// the engines sit side by side: mostly common sound with some width
			float L = RoarBody[0].P(RoarLp[0].P(NL * 1.0f + NR * 0.45f)) * RoarG * 1.6f;
			float Rr = RoarBody[1].P(RoarLp[1].P(NR * 1.0f + NL * 0.45f)) * RoarG * 1.6f;
			const float RuL = RumbleLp[0].P(BrownL * 9.f + BrownR * 4.f), RuR = RumbleLp[1].P(BrownR * 9.f + BrownL * 4.f);
			L += RuL * RumG;
			Rr += RuR * RumG;
			// afterburner crackle: sudden pressure steps that relax quickly
			if (R.F() < CrProb) Crackle += R.Range(0.3f, 1.f);
			Crackle *= 0.985f;
			const float Cr = CrackHp.P(Crackle) * 0.20f * AbS * Eng * DistG * Behind * (0.3f + 0.7f * Ext);
			// fan whine, both engines a little apart; soft partials only
			float Wh = 0.f;
			for (int32 e = 0; e < 2; ++e)
			{
				const float F = FanHz * (e ? 1.0045f : 1.f);
				static const float Mul[3] = { 1.f, 2.f, 0.37f }, Amp[3] = { 1.f, 0.28f, 0.55f };
				for (int32 k = 0; k < 3; ++k)
				{
					Ph[e][k] += F * Mul[k] * Dt;
					if (Ph[e][k] >= 1.f) Ph[e][k] -= 1.f;
					Wh += FMath::Sin(2.f * PI * Ph[e][k]) * Amp[k];
				}
			}
			Wh *= WhineG * (1.f + 0.25f * NL);
			const float Hiss = HissBp.P(WL - WR) * HissG;
			const float Nw = PinkW.P(R.S11());
			const float Wind = (WindBp.P(Nw) * 1.5f + WindLo.P(Nw) * 0.8f) * WindG;
			const float Dirty = DirtyBp.P(Nw + NL) * DirtyG * 1.6f;
			const float Buf = BufLp.P(BrownL * 14.f) * BuffetS * 0.6f * Fx * Near;
			const float Tyre = TyreLp.P(Nw) * RollS * 0.45f * Fx * Near;
			// gear hydraulics and locks
			MotorPh += (310.f + 12.f * Flut) * Dt;
			if (MotorPh >= 1.f) MotorPh -= 1.f;
			float Ev = (MotorPh * 2.f - 1.f) * 0.012f * GearMoveS;
			ClunkPh += 74.f * Dt;
			Ev += (FMath::Sin(2.f * PI * ClunkPh) + 0.35f * WL) * Clunk * 0.22f;
			Clunk *= 0.99955f;
			ThumpPh += 41.f * Dt;
			Ev += (FMath::Sin(2.f * PI * ThumpPh) * 0.8f + BrownR * 3.f) * Thump * 0.5f;
			Thump *= 0.99975f;
			Ev += ScreechBp.P(WR) * Screech * 0.5f;
			Screech *= 0.99985f;
			if (CrashT < 6.f)
			{
				Ev += (BrownL * 10.f + 0.35f * NL) * FMath::Exp(-CrashT * 1.3f) * FMath::Min(CrashT * 200.f, 1.f) * 1.4f;
				CrashT += Dt;
			}
			const float Mid = Cr + Wh + Hiss + Wind + Dirty + Buf + Tyre + Ev * Fx * Near;
			float Y[2] = { (L + Mid) * GL, (Rr + Mid) * GR };
			for (int32 c = 0; c < 2; ++c)
			{
				float X = OutHp[c].P(AirLp[c].P(CabLp[c].P(Y[c]))) * FadeS * P.VolMaster;
				X = FMath::Clamp(X, -3.f, 3.f);
				Out[(Base + i) * 2 + c] = X * (27.f + X * X) / (27.f + 9.f * X * X) * 0.95f;
			}
		}
	}
}
