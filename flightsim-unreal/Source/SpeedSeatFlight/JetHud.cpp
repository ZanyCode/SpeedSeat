#include "FlightHUD.h"
#include "CanvasPen.h"
#include "CessnaPawn.h"
#include "EurofighterRig.h"
#include "HudText.h"
#include "Engine/Canvas.h"

using HudText::EWeight;

/** The Eurofighter's head-up display, projected into the glass above the panel. */
void AFlightHUD::DrawJetHud(ACessnaPawn* P)
{
	const FJetModel& M = P->Model;
	// everything is computed on the glass in cm (x right, y up): where the ray from the eye to a point far away crosses it
	const FVector Eye = P->PilotEye(), Centre = UEurofighterRig::HudCentre, UpAxis = UEurofighterRig::HudUp;
	const FVector Normal = FVector::CrossProduct(FVector(0, 1, 0), UpAxis);
	const float Hw = UEurofighterRig::HudHalfW - 0.6f, Hh = UEurofighterRig::HudHalfH - 0.6f;
	const FTransform T = P->GetActorTransform();
	const FLinearColor Col(0.12f, 1.f, 0.24f, 1.f);
	// the projector stands in front of the lowest part of the glass, the heading scale keeps the top for itself
	const float Bottom = -7.6f;
	float Top = Hh;
	auto Glass = [&](const FVector& Dir, FVector2D& Out)      // Dir: aircraft axes
	{
		const double Dn = FVector::DotProduct(Dir, Normal);
		const double K = FVector::DotProduct(Centre - Eye, Normal) / (FMath::Abs(Dn) < 1e-4 ? 1e-4 : Dn);
		if (K <= 0.0) return false;
		const FVector Q = Eye + Dir * K - Centre;
		Out = FVector2D(Q.Y, FVector::DotProduct(Q, UpAxis));
		return true;
	};
	FCanvasPen Pen, Shade;                                        // dark edge below every line: readable over bright sand and cloud
	bool bBehind = false;
	auto Screen = [&](const FVector2D& G)
	{
		const FVector S = Canvas->Project(T.TransformPosition(Centre + FVector(0, G.X, 0) + UpAxis * G.Y));
		if (S.Z <= 0.f) bBehind = true;
		return FVector2D(S.X, S.Y);
	};
	Screen(FVector2D(0, 0));
	if (bBehind) return;                                          // looking backwards
	GlassBox = FBox2D(Screen(FVector2D(-Hw, Hh)) / Scale, Screen(FVector2D(Hw, Bottom)) / Scale);
	const float PxCm = FVector2D::Distance(Screen(FVector2D(-5, 0)), Screen(FVector2D(5, 0))) * 0.1f;
	const float Wd = FMath::Max(1.2f, PxCm * 0.12f);
	auto Seg = [&](FVector2D A, FVector2D B)
	{
		// clip to the glass
		double T0 = 0.0, T1 = 1.0;
		const FVector2D D = B - A;
		const double Pv[4] = { -D.X, D.X, -D.Y, D.Y }, Qv[4] = { A.X + Hw, Hw - A.X, A.Y - Bottom, Top - A.Y };
		for (int32 i = 0; i < 4; ++i)
		{
			if (FMath::Abs(Pv[i]) < 1e-9) { if (Qv[i] < 0.0) return; continue; }
			const double R = Qv[i] / Pv[i];
			if (Pv[i] < 0.0) T0 = FMath::Max(T0, R); else T1 = FMath::Min(T1, R);
		}
		if (T0 >= T1) return;
		const FVector2D S0 = Screen(A + D * T0), S1 = Screen(A + D * T1);
		Pen.Line(S0, S1, Col, Wd);
		Shade.Line(S0, S1, FLinearColor(0.f, 0.03f, 0.f, 0.38f), Wd * 2.4f);
	};
	auto Label = [&](const FString& S, FVector2D G, float HeightCm, float Align)   // Align 0 left, 0.5 middle, 1 right
	{
		if (FMath::Abs(G.X) > Hw || G.Y < Bottom || G.Y > Top) return;
		const FVector2D Q = Screen(G);
		const float Px = HeightCm * PxCm * 0.95f;
		HudText::Draw(Canvas, S, Q.X, Q.Y, Px, Col, EWeight::SemiBold, Align, 0.7f);   // dark edge: readable over bright grass
		if (!Fight.bArms) return;
		const float Wt = HudText::Width(S, Px, EWeight::SemiBold);
		Take((Q.X - Wt * Align - 6.f) / Scale, (Q.Y - Px * 0.6f) / Scale, (Wt + 12.f) / Scale, Px * 1.2f / Scale);      // the signs of the fight keep off
	};

	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	// pitch ladder: a point at climb angle D, Side degrees beside the heading
	const FQuat Q = T.GetRotation();
	auto World = [&](float D, float Side, FVector2D& G)
	{
		return Glass(Q.UnrotateVector(FRotator(D, Q.Rotator().Yaw, 0.f).RotateVector(FVector(FMath::Cos(FMath::DegreesToRadians(Side)), FMath::Sin(FMath::DegreesToRadians(Side)), 0.f))), G);
	};
	Top = Hh - 3.6f;
	const int32 Mid = FMath::RoundToInt(Pitch / 5.f) * 5;
	for (int32 D = Mid - 15; D <= Mid + 15; D += 5)
	{
		if (FMath::Abs(D) > 85 || (D != 0 && Fight.bArms && Fight.bTarget)) continue;      // a target in view: only the horizon stays
		const float In = 2.2f, Outer = D == 0 ? 10.f : 5.f;
		for (float S : { -1.f, 1.f })
		{
			FVector2D A, B, E;
			if (!World(D, S * In, A) || !World(D, S * Outer, B)) continue;
			if (D != 0 && (FMath::Min(A.Y, B.Y) < Bottom + 0.3 || FMath::Max(A.Y, B.Y) > Top - 0.3)) continue;      // whole rungs only
			if (D < 0)                                             // below the horizon: dashed
			{
				for (int32 k = 0; k < 3; ++k) Seg(FMath::Lerp(A, B, k / 3.0), FMath::Lerp(A, B, (k + 0.6) / 3.0));
			}
			else Seg(A, B);
			if (D != 0 && World(D + (D > 0 ? -0.7f : 0.7f), S * Outer, E)) Seg(B, E);
			if (D != 0 && World(D, S * (Outer + 1.0f), E)) Label(FString::FromInt(FMath::Abs(D)), E, 0.95f, 0.5f);
		}
	}
	// flight path marker
	FVector2D V;
	const FVector Vb = M.VelBody;
	if (Vb.Size() > 15.0 && Glass(FVector(Vb.X, Vb.Y, -Vb.Z).GetSafeNormal(), V))
	{
		V.X = FMath::Clamp(V.X, -Hw + 1.6, Hw - 1.6);
		V.Y = FMath::Clamp(V.Y, Bottom + 0.6, Top - 1.0);
		for (int32 k = 0; k < 12; ++k)
		{
			const double A0 = k * PI / 6.0, A1 = (k + 1) * PI / 6.0;
			Seg(V + FVector2D(FMath::Cos(A0), FMath::Sin(A0)) * 0.5, V + FVector2D(FMath::Cos(A1), FMath::Sin(A1)) * 0.5);
		}
		Seg(V + FVector2D(0.5, 0), V + FVector2D(1.3, 0));
		Seg(V - FVector2D(0.5, 0), V - FVector2D(1.3, 0));
		Seg(V + FVector2D(0, 0.5), V + FVector2D(0, 1.0));
	}
	// boresight cross: where the nose points
	FVector2D N0;
	if (Glass(FVector(1, 0, 0), N0)) { Seg(N0 - FVector2D(0.5, 0), N0 + FVector2D(0.5, 0)); Seg(N0 - FVector2D(0, 0.5), N0 + FVector2D(0, 0.5)); }

	Top = Hh;
	// fixed read-outs: speed and height framed beside the horizon, the small ones in two columns below them
	const double Tx = 15.4, Y = 1.6;
	auto Frame = [&](double X0, double X1)
	{
		const double Y0 = Y - 1.25, Y1 = Y + 1.25;
		Seg(FVector2D(X0, Y0), FVector2D(X1, Y0));
		Seg(FVector2D(X1, Y0), FVector2D(X1, Y1));
		Seg(FVector2D(X1, Y1), FVector2D(X0, Y1));
		Seg(FVector2D(X0, Y1), FVector2D(X0, Y0));
	};
	Frame(-Tx - 0.5, -Tx + 3.8);
	Frame(Tx - 5.4, Tx + 0.5);
	Label(FString::Printf(TEXT("%.0f"), M.IasMs * 1.9438f), FVector2D(-Tx + 3.3, Y), 1.75f, 1.f);
	Label(FString::Printf(TEXT("%.0f"), -M.PosNed.Z * 3.2808f), FVector2D(Tx, Y), 1.75f, 1.f);
	Label(TEXT("KT"), FVector2D(-Tx - 0.4, Y + 2.2), 1.0f, 0.f);
	Label(TEXT("FT"), FVector2D(Tx + 0.4, Y + 2.2), 1.0f, 1.f);
	auto Row = [&](int32 N, bool bRight, const TCHAR* Name, const FString& Value)
	{
		const double Ry = Y - 3.4 - 1.6 * N;
		Label(Name, FVector2D(bRight ? Tx - 5.2 : -Tx - 0.4, Ry), 1.15f, 0.f);
		Label(Value, FVector2D(bRight ? Tx + 0.4 : -Tx + 3.8, Ry), 1.15f, 1.f);
	};
	Row(0, false, TEXT("M"), FString::Printf(TEXT("%.2f"), UEurofighterRig::ShownMach(M)));
	Row(1, false, TEXT("G"), FString::Printf(TEXT("%.1f"), M.LoadFactor));
	Row(2, false, TEXT("A"), FString::Printf(TEXT("%.0f"), M.AlphaDeg));
	if (P->AltitudeAglM > 0.f || M.bOnGround) Row(0, true, TEXT("R"), FString::Printf(TEXT("%.0f"), FMath::Max(P->AltitudeAglM, 0.f) * 3.2808f));
	int32 Next = 1;                                               // states: only what is out or lit
	auto State = [&](const TCHAR* S) { Label(S, FVector2D(Tx + 0.4, Y - 3.4 - 1.6 * Next++), 1.15f, 1.f); };
	if (M.Afterburner > 0.05f) State(TEXT("NB"));
	if (M.GearActual > 0.01f) State(M.GearActual > 0.99f ? TEXT("FAHRWERK") : TEXT("FW LÄUFT"));
	if (M.AirbrakeActual > 0.05f) State(TEXT("BREMSE"));
	// heading scale along the top
	const double Ht = Hh - 2.2;
	Label(FString::Printf(TEXT("%03d"), FMath::RoundToInt(Heading + 360.f) % 360), FVector2D(0, Hh - 0.9), 1.5f, 0.5f);
	Seg(FVector2D(0, Ht), FVector2D(-0.3, Ht + 0.5));
	Seg(FVector2D(0, Ht), FVector2D(0.3, Ht + 0.5));
	for (int32 k = FMath::CeilToInt((Heading - 15.f) / 5.f); k * 5 <= Heading + 15.f; ++k)
	{
		const double Hx = (k * 5 - Heading) * 0.45;
		Seg(FVector2D(Hx, Ht - 0.1), FVector2D(Hx, Ht - (k % 2 ? 0.4 : 0.7)));
	}
	if (M.StallWarning > 0.5f && !M.bOnGround) Label(TEXT("ANSTELLWINKEL"), FVector2D(0, -4.0), 1.0f, 0.5f);
	Shade.Flush(Canvas);
	Pen.Flush(Canvas);
}
