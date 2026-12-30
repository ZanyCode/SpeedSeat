// The map (FFlightMap), and what the HUD draws with it: minimap, large map and the greeting of Isla Tormenta.
#include "FlightMap.h"
#include "CanvasPen.h"
#include "CessnaPawn.h"
#include "ControlRows.h"
#include "FlightEggs.h"
#include "FlightHUD.h"
#include "FortState.h"
#include "HudStyle.h"
#include "HudText.h"
#include "Dom/JsonObject.h"
#include "Engine/Canvas.h"
#include "Engine/Texture2D.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TextureResource.h"

using HudText::EWeight;
using namespace HudStyle;

namespace
{
	const FLinearColor MapSea = FLinearColor::FromSRGBColor(FColor(11, 32, 52));      // SEA in make_map.py
	const FLinearColor Ochre(0.90f, 0.42f, 0.05f);                                    // Isla Tormenta
	const FLinearColor RoadCol(0.80f, 0.74f, 0.60f), TrackCol(0.52f, 0.44f, 0.30f), ShoreCol(0.86f, 0.80f, 0.60f);
	const FLinearColor Shade(0.f, 0.004f, 0.010f, 0.85f);                             // dark edge round every symbol
	constexpr double IslandSide = 10080.0;

	FString Far(double M) { return M < 950.0 ? FString::Printf(TEXT("%d m"), FMath::RoundToInt32(M / 10.0) * 10) : FString::Printf(TEXT("%.1f km"), M * 0.001).Replace(TEXT("."), TEXT(",")); }
	float HeadingOf(const ACessnaPawn* P)
	{
		if (P->IsWalker()) return P->Model.Walk.HeadingDeg;
		float Roll, Pitch, Heading;
		P->Model.GetEulerDeg(Roll, Pitch, Heading);
		return Heading;
	}

	/** The player's own arrow, others the same in another colour. */
	void Arrow(FCanvasPen& Pen, const FVector2D& O, const FVector2D& F, float S, const FLinearColor& C)
	{
		const FVector2D R(-F.Y, F.X);
		auto One = [&](double K, const FLinearColor& Col)
		{
			const FVector2D Tip = O + F * (S * 1.05 + K * 1.6), Tail = O - F * (S * 0.42 - K * 0.2), Back = O - F * (S * 0.85 + K * 0.8), Side = R * (S * 0.72 + K);
			Pen.Tri(Tip, Back + Side, Tail, Col);
			Pen.Tri(Tip, Tail, Back - Side, Col);
			if (K > 0.0) return;
			// smooth edges
			for (const FVector2D& Q : { Back + Side, Back - Side }) { Pen.Line(Tip, Q, Col, 1.f); Pen.Line(Q, Tail, Col, 1.f); }
		};
		One(FMath::Max(1.5, S * 0.22), Shade);
		One(0.0, C);
	}

	/** Sign of the airfield (a short runway) or of Isla Tormenta (its storm bird). */
	void Sign(FCanvasPen& Pen, const FVector2D& O, float S, bool bFort)
	{
		Pen.Disk(O, S * 1.32f, Shade);
		Pen.Disk(O, S * 1.12f, bFort ? Ochre : On * 1.4f);
		if (!bFort)
		{
			const FVector2D D(0.42 * S, -0.56 * S);
			Pen.Line(O - D, O + D, White, S * 0.44f);
			return;
		}
		const FLinearColor Dark(0.02f, 0.015f, 0.01f);
		for (const float X : { -1.f, 1.f })
		{
			Pen.Tri(O + FVector2D(0, 0.42) * S, O + FVector2D(0, -0.14) * S, O + FVector2D(0.86 * X, -0.46) * S, Dark);
			Pen.Tri(O + FVector2D(0, 0.10) * S, O + FVector2D(0.24 * X, 0.76) * S, O + FVector2D(0, 0.60) * S, Dark);
		}
		Pen.Disk(O + FVector2D(0, -0.20) * S, S * 0.20f, Dark);
	}

	void EggDot(FCanvasPen& Pen, const FVector2D& O, float Unit)
	{
		Pen.Disk(O, 6.5f * Unit, Shade);
		Pen.Disk(O, 4.5f * Unit, Accent);
	}
}

// ------------------------------------------------------------------ FFlightMap ---

const FFlightMap& FFlightMap::Get()
{
	static FFlightMap* Map = new FFlightMap();      // for good: it holds textures, which must not be let go after the engine
	return *Map;
}

FFlightMap::FFlightMap()
{
	Island.Reset(LoadObject<UTexture2D>(nullptr, TEXT("/Game/Flight/Map/T_Map_Island.T_Map_Island"), nullptr, LOAD_NoWarn | LOAD_Quiet));
	Fort.Reset(LoadObject<UTexture2D>(nullptr, TEXT("/Game/Flight/Map/T_Map_Fort.T_Map_Fort"), nullptr, LOAD_NoWarn | LOAD_Quiet));
	FString Text;
	TSharedPtr<FJsonObject> J;
	const FString File = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data/map.json"));
	if (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), J) || !J.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("FlightMap: %s cannot be read (Tools/make_map.py writes it)"), *File);
		Runways.Add({ -650.0, -2700.0, 30.f, 1300.f, 30.f });
		Runways.Add({ 600.0, 11150.0, 90.f, 1600.f, 45.f });
		return;
	}
	using FValues = TArray<TSharedPtr<FJsonValue>>;
	auto Num = [](const FValues& A, int32 I) { return A.IsValidIndex(I) ? A[I]->AsNumber() : 0.0; };
	const FValues& F = J->GetArrayField(TEXT("fort"));
	FortN = Num(F, 0); FortE = Num(F, 1); FortSide = Num(F, 2);
	for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("runways")))
	{
		const TSharedPtr<FJsonObject> O = V->AsObject();
		Runways.Add({ O->GetNumberField(TEXT("x")), O->GetNumberField(TEXT("y")), float(O->GetNumberField(TEXT("heading"))), float(O->GetNumberField(TEXT("length"))), float(O->GetNumberField(TEXT("width"))) });
	}
	for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("places"))) { const FValues& A = V->AsArray(); Places.Add({ A[0]->AsString(), Num(A, 1), Num(A, 2), int32(Num(A, 3)) }); }
	for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("areas"))) { const FValues& A = V->AsArray(); Areas.Add(FBox2D(FVector2D(Num(A, 0), Num(A, 1)), FVector2D(Num(A, 2), Num(A, 3)))); }
	for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("houses")))
	{
		const FValues& A = V->AsArray();
		const double Yaw = FMath::DegreesToRadians(Num(A, 2)), C = FMath::Cos(Yaw), S = FMath::Sin(Yaw);
		const double X[4] = { Num(A, 3), Num(A, 5), Num(A, 5), Num(A, 3) }, Y[4] = { Num(A, 4), Num(A, 4), Num(A, 6), Num(A, 6) };
		FHouse H;
		for (int32 i = 0; i < 4; ++i) { H.C[i] = FVector2D(Num(A, 0) + X[i] * C - Y[i] * S, Num(A, 1) + X[i] * S + Y[i] * C); HouseBox += H.C[i]; }
		Houses.Add(H);
	}
	for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("lines")))
	{
		// in short pieces, so that only those near the frame have to be looked at
		const FValues& A = V->AsArray();
		const FValues& Pts = A[1]->AsArray();
		const int32 Count = Pts.Num() / 2;
		for (int32 i = 0; i + 1 < Count; i += 16)
		{
			FLine L;
			L.Kind = int32(Num(A, 0));
			for (int32 k = i; k < FMath::Min(i + 17, Count); ++k) { L.P.Add(FVector2D(Num(Pts, 2 * k), Num(Pts, 2 * k + 1))); L.Box += L.P.Last(); }
			Lines.Add(MoveTemp(L));
		}
	}
}

void FFlightMap::DrawGround(UCanvas* Canvas, const FView& V, float Radius, float Alpha, float Bright) const
{
	// the frame as a fan round its middle, the corners round
	const FVector2D Size = V.Max - V.Min, O = (V.Min + V.Max) * 0.5;
	const double R = FMath::Clamp(double(Radius), 0.0, 0.5 * FMath::Min(Size.X, Size.Y));
	TArray<FVector2D> P;
	const FVector2D C[4] = { FVector2D(V.Max.X - R, V.Min.Y + R), FVector2D(V.Max.X - R, V.Max.Y - R), FVector2D(V.Min.X + R, V.Max.Y - R), FVector2D(V.Min.X + R, V.Min.Y + R) };
	const int32 Steps = R > 1.0 ? 6 : 0;
	for (int32 k = 0; k < 4; ++k)
		for (int32 i = 0; i <= Steps; ++i)
		{
			const double A = FMath::DegreesToRadians(90.0 * (k + (Steps ? double(i) / Steps : 0.5)));
			P.Add(C[k] + FVector2D(FMath::Sin(A), -FMath::Cos(A)) * R);
		}
	FCanvasPen Pen;
	const FLinearColor Sea(MapSea.R * Bright, MapSea.G * Bright, MapSea.B * Bright, Alpha);
	for (int32 i = 0; i < P.Num(); ++i) Pen.Tri(O, P[i], P[(i + 1) % P.Num()], Sea);
	Pen.Flush(Canvas);

	const FBox2D Seen = V.Seen();
	auto Picture = [&](const UTexture2D* T, double N, double E, double Side)
	{
		if (!T || !T->GetResource() || !Seen.Intersect(FBox2D(FVector2D(N - Side * 0.5, E - Side * 0.5), FVector2D(N + Side * 0.5, E + Side * 0.5)))) return;
		auto Uv = [&](const FVector2D& Q) { const FVector2D W = V.World(Q); return FVector2D((W.Y - E) / Side + 0.5, 0.5 - (W.X - N) / Side); };
		TArray<FCanvasUVTri> Tris;
		for (int32 i = 0; i < P.Num(); ++i)
		{
			FCanvasUVTri Tr;
			Tr.V0_Pos = O; Tr.V1_Pos = P[i]; Tr.V2_Pos = P[(i + 1) % P.Num()];
			Tr.V0_UV = Uv(Tr.V0_Pos); Tr.V1_UV = Uv(Tr.V1_Pos); Tr.V2_UV = Uv(Tr.V2_Pos);
			Tr.V0_Color = Tr.V1_Color = Tr.V2_Color = FLinearColor(Bright, Bright, Bright, Alpha);
			Tris.Add(Tr);
		}
		FCanvasTriangleItem Item(Tris, T->GetResource());
		Item.BlendMode = SE_BLEND_Translucent;
		Canvas->DrawItem(Item);
	};
	Picture(Island.Get(), 0.0, 0.0, IslandSide);
	Picture(Fort.Get(), FortN, FortE, FortSide);
}

bool FFlightMap::Clip(const FView& V, FVector2D& A, FVector2D& B, double Rim)
{
	double T0 = 0.0, T1 = 1.0;
	const FVector2D D = B - A;
	const double P[4] = { -D.X, D.X, -D.Y, D.Y }, Q[4] = { A.X - V.Min.X - Rim, V.Max.X - Rim - A.X, A.Y - V.Min.Y - Rim, V.Max.Y - Rim - A.Y };
	for (int32 i = 0; i < 4; ++i)
	{
		if (FMath::Abs(P[i]) < 1e-9) { if (Q[i] < 0.0) return false; continue; }
		const double R = Q[i] / P[i];
		if (P[i] < 0.0) T0 = FMath::Max(T0, R); else T1 = FMath::Min(T1, R);
	}
	if (T0 >= T1) return false;
	B = A + D * T1;
	A = A + D * T0;
	return true;
}

void FFlightMap::AddLines(FCanvasPen& Pen, const FView& V, float Unit) const
{
	const double M = V.MPerPx * Unit;      // metres per point of the layout: the same choice on every screen
	const FBox2D Seen = V.Seen();
	auto Shape = [&](const FVector2D* C, const FLinearColor& Col)
	{
		FVector2D S[4];
		for (int32 i = 0; i < 4; ++i) { S[i] = V.At(C[i].X, C[i].Y); if (!V.Inside(S[i], 1.0)) return; }
		Pen.Quad(S[0], Col, S[1], Col, S[2], Col, S[3], Col);
	};
	if (M < 14.0)
		for (const FBox2D& A : Areas)
		{
			if (!Seen.Intersect(A)) continue;
			const FVector2D C[4] = { A.Min, FVector2D(A.Max.X, A.Min.Y), A.Max, FVector2D(A.Min.X, A.Max.Y) };
			Shape(C, FLinearColor(0.42f, 0.44f, 0.44f, 0.55f));
		}
	// 0 coast, 1 roads, 2 tracks: as wide as they are, but always to be seen; from how many metres per point on they are left out
	const float Width[3] = { 1.4f * Unit, float(FMath::Clamp(6.0 / V.MPerPx, 1.3 * Unit, 9.0 * Unit)), float(FMath::Clamp(3.0 / V.MPerPx, 0.9 * Unit, 5.0 * Unit)) };
	const double Most[3] = { 3.2, 16.0, 3.0 };
	const FLinearColor Cols[3] = { ShoreCol, RoadCol, TrackCol };
	for (const int32 Kind : { 0, 2, 1 })
	{
		if (M > Most[Kind]) continue;
		for (const FLine& L : Lines)
		{
			if (L.Kind != Kind || !Seen.Intersect(L.Box)) continue;
			FVector2D Last = V.At(L.P[0].X, L.P[0].Y);
			for (int32 i = 1; i < L.P.Num(); ++i)
			{
				const FVector2D Next = V.At(L.P[i].X, L.P[i].Y);
				FVector2D A = Last, B = Next;
				if (Clip(V, A, B, 1.0)) Pen.Line(A, B, Cols[Kind], Width[Kind]);
				Last = Next;
			}
		}
	}
	if (M < 2.6 && HouseBox.bIsValid && Seen.Intersect(HouseBox)) for (const FHouse& H : Houses) if (Seen.IsInside(H.C[0])) Shape(H.C, FLinearColor(0.62f, 0.25f, 0.13f));
}

namespace
{
	/** Point of a runway on the screen, 0 to 1 from end to end. */
	FVector2D Along(const FFlightMap::FRunway& R, const FFlightMap::FView& V, double T)
	{
		const double A = FMath::DegreesToRadians(double(R.Heading)), K = (T - 0.5) * R.Length;
		return V.At(R.N + FMath::Cos(A) * K, R.E + FMath::Sin(A) * K);
	}
}

void FFlightMap::AddRunway(FCanvasPen& Pen, const FView& V, const FRunway& R, const FLinearColor& C, float LeastPx) const
{
	const double A = FMath::DegreesToRadians(double(R.Heading)), Dn = FMath::Cos(A) * R.Length * 0.5, De = FMath::Sin(A) * R.Length * 0.5;
	FVector2D P = V.At(R.N - Dn, R.E - De), Q = V.At(R.N + Dn, R.E + De);
	const float W = FMath::Max(float(R.Width / V.MPerPx), LeastPx);
	if (!Clip(V, P, Q, W * 0.5 + 1.0)) return;
	const FVector2D D = (Q - P).GetSafeNormal() * (W * 0.28);
	Pen.Line(P - D, Q + D, FLinearColor(0.f, 0.004f, 0.010f, 0.85f), W * 1.55f);
	Pen.Line(P, Q, C, W);
	if (W < 2.2f * LeastPx) return;
	// from close by the asphalt with its lines, so that the white arrow can be seen on it
	const FVector2D U = (Q - P).GetSafeNormal() * (W * 0.10);
	Pen.Line(P + U, Q - U, FLinearColor(0.075f, 0.085f, 0.095f), W * 0.80f);
	const double Long = (Q - P).Size(), Step = 60.0 / V.MPerPx;
	const FVector2D Way = Along(R, V, 1.0) - Along(R, V, 0.0);
	const int32 Num = FMath::Max(1, int32(Way.Size() / Step));
	for (int32 i = 0; i < Num && Long > Step; ++i)
	{
		FVector2D A0 = Along(R, V, (i + 0.25) / Num), B0 = Along(R, V, (i + 0.75) / Num);
		if (Clip(V, A0, B0, 2.0)) Pen.Line(A0, B0, C, FMath::Max(1.2f, W * 0.07f));
	}
}

// ------------------------------------------------------------------ minimap ---

void AFlightHUD::LoadMapOptions()
{
	FConfigFile Cfg;
	Cfg.Read(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")));
	Cfg.GetInt(TEXT("hud"), TEXT("map"), MiniMap);
	MiniMap = FMath::Clamp(MiniMap, 0, 2);
	Cfg.GetBool(TEXT("hud"), TEXT("tormenta_seen"), bFortSeen);
}

void AFlightHUD::SaveMapOptions() const
{
	const FString Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini"));
	FConfigFile Cfg;
	Cfg.Read(Path);
	Cfg.SetInt64(TEXT("hud"), TEXT("map"), MiniMap);
	Cfg.SetBool(TEXT("hud"), TEXT("tormenta_seen"), bFortSeen);
	Cfg.Dirty = true;
	Cfg.Write(Path);
}

/** Runways and the other players. */
void AFlightHUD::AddMapSymbols(FCanvasPen& Pen, const FFlightMap::FView& V, ACessnaPawn* P, float S)
{
	const FFlightMap& Map = FFlightMap::Get();
	for (const FFlightMap::FRunway& R : Map.Runways) Map.AddRunway(Pen, V, R, White, 0.42f * S);
	if (!P->Net) return;
	for (const FFlightNet::FPeer& Peer : P->Net->GetPeers())
	{
		const ACessnaPawn* O = Peer.Pawn.Get();
		if (!O) continue;
		const FVector2D Q = V.At(O->GetActorLocation().X * 0.01, O->GetActorLocation().Y * 0.01);
		if (V.Inside(Q, S)) Arrow(Pen, Q, V.Dir(O->GetActorRotation().Yaw), S * 0.9f, Good);
	}
}

void AFlightHUD::DrawMiniMap(ACessnaPawn* P)
{
	if (MiniMap == 2) return;
	const FFlightMap& Map = FFlightMap::Get();
	constexpr float Size = 272.f, Border = 24.f;
	const float X = FullW - Border - Size, Y = 16.f, Heading = HeadingOf(P);

	// half the width in metres: the way of about half a minute, and more from high up, where one sees further
	const float V = float(P->Model.VelBody.Size()), Up = FMath::Max(P->AltitudeAglM, 0.f);
	const float Want = P->IsWalker() ? 220.f : P->IsJeep() ? FMath::Clamp(340.f + 22.f * V, 340.f, 900.f) : P->IsToy() ? FMath::Clamp(200.f + 14.f * V + 2.f * Up, 200.f, 700.f)
		: P->IsJet() ? FMath::Clamp(1400.f + 14.f * V + 2.2f * Up, 1400.f, 8000.f) : FMath::Clamp(1000.f + 20.f * V + 2.5f * Up, 1000.f, 5000.f);
	const float Dt = GetWorld()->GetDeltaSeconds();
	MapRange = MapRange <= 0.f || MapRange > Want * 4.f || MapRange < Want * 0.25f ? Want : MapRange * FMath::Pow(Want / MapRange, 1.f - FMath::Exp(-Dt * 0.9f));

	FFlightMap::FView M;
	M.Min = FVector2D(X, Y) * Scale;
	M.Max = FVector2D(X + Size, Y + Size) * Scale;
	M.Mid = (M.Min + M.Max) * 0.5;
	M.TurnDeg = MiniMap == 1 ? Heading : 0.f;
	M.MPerPx = MapRange / (Size * 0.5 * Scale);
	if (MiniMap == 1) M.Mid.Y += Size * 0.16 * Scale;      // forwards one wants to see more than backwards
	M.N = P->Model.PosNed.X;
	M.E = P->Model.PosNed.Y;
	const float R = 12.f * Scale;
	Map.DrawGround(Canvas, M, R, 0.94f);
	FCanvasPen Pen;
	Map.AddLines(Pen, M, Scale);
	if (const AFlightEggs* Eg = AFlightEggs::Get(GetWorld()))
		for (const AFlightEggs::FEgg& E : Eg->Eggs)
			if (Eg->Found.Contains(E.Id))
				if (const FVector2D Q = M.At(E.Pos.X * 0.01, E.Pos.Y * 0.01); M.Inside(Q, 8.0 * Scale)) EggDot(Pen, Q, 0.8f * Scale);
	AddMapSymbols(Pen, M, P, 11.f * Scale);

	// what lies outside stands at the rim with its distance
	struct FRim { double N, E; bool bFort; };
	const double Rwy = FMath::DegreesToRadians(double(Map.Runways[0].Heading)), Rn = FMath::Cos(Rwy) * Map.Runways[0].Length * 0.5, Re = FMath::Sin(Rwy) * Map.Runways[0].Length * 0.5;
	FVector2D Ra = M.At(Map.Runways[0].N - Rn, Map.Runways[0].E - Re), Rb = M.At(Map.Runways[0].N + Rn, Map.Runways[0].E + Re);
	const bool bRunwaySeen = FFlightMap::Clip(M, Ra, Rb, 8.0 * Scale);
	struct FText { FString S; FVector2D At; float Align; };
	TArray<FText> Texts;
	TArray<FVector2D> Taken;
	const FRim Rims[] = { { Map.FortN, Map.FortE, true }, { Map.Runways[0].N, Map.Runways[0].E, false } };
	const FVector2D Middle = (M.Min + M.Max) * 0.5;
	for (const FRim& G : Rims)
	{
		const FVector2D Q = M.At(G.N, G.E);
		if (G.bFort ? M.Inside(Q, -900.0 / M.MPerPx) : bRunwaySeen) continue;      // a part of the island is in the picture
		const FVector2D D = (Q - M.Mid).GetSafeNormal();
		// from the own place outwards until the border
		const double In = 25.0 * Scale;
		const double Tx = FMath::Abs(D.X) < 1e-6 ? 1e9 : ((D.X > 0 ? M.Max.X - In : M.Min.X + In) - M.Mid.X) / D.X, Ty = FMath::Abs(D.Y) < 1e-6 ? 1e9 : ((D.Y > 0 ? M.Max.Y - In : M.Min.Y + In) - M.Mid.Y) / D.Y;
		FVector2D At = M.Mid + D * FMath::Min(Tx, Ty);
		for (const FVector2D& O : Taken)
			if (FMath::Abs(At.X - O.X) < 110.0 * Scale && FMath::Abs(At.Y - O.Y) < 32.0 * Scale)
			{
				const bool bUp = O.Y - 34.0 * Scale > M.Min.Y + In && (At.Y < O.Y || O.Y + 34.0 * Scale > M.Max.Y - In);
				At.Y = O.Y + (bUp ? -34.0 : 34.0) * Scale;
			}
		Taken.Add(At);
		const FVector2D Side(-D.Y, D.X);
		for (const double K : { 3.0, 0.0 })      // the tip that shows the way, with a dark edge
			Pen.Convex({ At + D * (20.0 + K * 0.9) * Scale, At + D * 4.0 * Scale + Side * (9.5 + K) * Scale, At + D * 4.0 * Scale - Side * (9.5 + K) * Scale }, K > 0.0 ? Shade : White);
		Sign(Pen, At, 9.5f * Scale, G.bFort);
		const bool bLeft = At.X > Middle.X;                    // the text stands on the inner side
		Texts.Add({ Far(FVector2D(G.N - M.N, G.E - M.E).Size()), At + FVector2D((bLeft ? -17.0 : 17.0) * Scale, 0.0), bLeft ? 1.f : 0.f });
	}
	Arrow(Pen, M.Mid, M.Dir(Heading), 12.f * Scale, White);
	Pen.RoundFrame(X * Scale, Y * Scale, Size * Scale, Size * Scale, R, FMath::Max(1.f, 1.5f * Scale), Fade(Edge, 0.55f), Fade(Edge, 0.35f));
	// north
	{
		const FVector2D D = M.Dir(0.0), Half = (M.Max - M.Min) * 0.5 - FVector2D(14.0, 14.0) * Scale;
		const double T = FMath::Min(Half.X / FMath::Max(FMath::Abs(D.X), 1e-6), Half.Y / FMath::Max(FMath::Abs(D.Y), 1e-6));
		const FVector2D Q = Middle + D * T;
		bool bFree = true;
		for (const FVector2D& K : Taken)      // the sign with its number beside it
		{
			const double Reach = (K.X > Middle.X ? -92.0 : 92.0) * Scale;
			bFree &= !(FMath::Abs(Q.Y - K.Y) < 27.0 * Scale && Q.X > FMath::Min(K.X + Reach, K.X - 30.0 * Scale) && Q.X < FMath::Max(K.X + Reach, K.X + 30.0 * Scale));
		}
		if (bFree) { Pen.Disk(Q, 11.f * Scale, Fade(Shade, 0.8f)); Texts.Add({ TEXT("N"), Q, 0.5f }); }
	}
	// scale: a round number of metres, in the corner that no marker stands in
	static const float Rounds[] = { 50, 100, 200, 500, 1000, 2000, 5000 };
	float Round = 50.f;
	for (const float Q : Rounds) if (Q / M.MPerPx < 74.0 * Scale) Round = Q;
	bool bCorner = true;
	for (const FVector2D& K : Taken) bCorner &= !(K.X < Middle.X && K.Y > M.Max.Y - 62.0 * Scale);
	const float Sw = float(Round / M.MPerPx), Sx = bCorner ? (X + 12.f) * Scale : (X + Size - 12.f) * Scale - Sw, Sy = (Y + Size - 11.f) * Scale;
	Pen.Line(FVector2D(Sx, Sy), FVector2D(Sx + Sw, Sy), Shade, 4.5f * Scale);
	Pen.Line(FVector2D(Sx, Sy), FVector2D(Sx + Sw, Sy), White, 2.f * Scale);
	Pen.Flush(Canvas);
	HudText::Draw(Canvas, Round < 1000.f ? FString::Printf(TEXT("%.0f m"), Round) : FString::Printf(TEXT("%.0f km"), Round * 0.001f), bCorner ? Sx : Sx + Sw, Sy - 12.f * Scale, 15.f * Scale, White, EWeight::SemiBold, bCorner ? 0.f : 1.f, 1.f);
	for (const FText& T : Texts) HudText::Draw(Canvas, T.S, T.At.X, T.At.Y, 17.f * Scale, White, EWeight::SemiBold, T.Align, 1.4f);
}

// ------------------------------------------------------------------ large map ---

void AFlightHUD::OpenMapPage(ACessnaPawn* P, bool bFromGame)
{
	if (bFromGame) P->SetMenuOpen(true);
	Page = EPage::Map;
	bKeysOnly = bFromGame;       // Esc and the key itself lead straight back into the game
	bNavReady = false;
	MapPart = 0;
}

void AFlightHUD::DrawMapPage(ACessnaPawn* P)
{
	const FFlightMap& Map = FFlightMap::Get();
	const AFlightEggs* Eg = AFlightEggs::Get(GetWorld());
	const FVector2D Me(P->Model.PosNed.X, P->Model.PosNed.Y);
	DrawRect(FLinearColor(0.002f, 0.005f, 0.014f, 0.70f), 0, 0, Canvas->ClipX, Canvas->ClipY);
	constexpr float Out = 32.f, SideW = 348.f;
	const float Mw = FullW - 2.f * Out - SideW - 16.f, Mh = FullH - 2.f * Out;

	FFlightMap::FView M;
	M.Min = FVector2D(Out, Out) * Scale;
	M.Max = FVector2D(Out + Mw, Out + Mh) * Scale;
	M.Mid = (M.Min + M.Max) * 0.5;
	double High = 10600.0, Wide = 18900.0;      // metres that must fit
	M.N = 0.0; M.E = 4250.0;
	if (MapPart == 1) { High = 9700.0; Wide = 10200.0; M.E = 0.0; }
	if (MapPart == 2) { High = 3000.0; Wide = 3600.0; M.N = Map.FortN; M.E = Map.FortE; }
	M.MPerPx = FMath::Max(High / (Mh * Scale), Wide / (Mw * Scale));
	const float R = 12.f * Scale;
	Map.DrawGround(Canvas, M, R);

	FCanvasPen Pen;
	const double Grid = MapPart == 2 ? 500.0 : 2000.0;
	const FVector2D W0 = M.World(FVector2D(M.Min.X, M.Max.Y)), W1 = M.World(FVector2D(M.Max.X, M.Min.Y));
	for (double N = FMath::CeilToDouble(W0.X / Grid) * Grid; N < W1.X; N += Grid) { const double Y = M.At(N, M.E).Y; Pen.Line(FVector2D(M.Min.X, Y), FVector2D(M.Max.X, Y), Fade(Edge, 0.09f), FMath::Max(1.f, Scale)); }
	for (double E = FMath::CeilToDouble(W0.Y / Grid) * Grid; E < W1.Y; E += Grid) { const double X = M.At(M.N, E).X; Pen.Line(FVector2D(X, M.Min.Y), FVector2D(X, M.Max.Y), Fade(Edge, 0.09f), FMath::Max(1.f, Scale)); }
	Map.AddLines(Pen, M, Scale);
	AddMapSymbols(Pen, M, P, (MapPart == 0 ? 11.f : 14.f) * Scale);

	// names: each takes the first free place beside its point, the important ones first
	TArray<FBox2D> Used;
	struct FText { FString S; FVector2D At; float Px; FLinearColor C; };
	TArray<FText> Texts;
	const FVector2D Own = M.At(Me.X, Me.Y);
	const bool bOwnIn = M.Inside(Own, 14.0 * Scale);
	auto Block = [&](const FVector2D& O, double K) { Used.Add(FBox2D(O - FVector2D(K, K), O + FVector2D(K, K))); };
	if (bOwnIn) Block(Own, 24.0 * Scale);
	// the runways and the secrets keep their place free
	for (const FFlightMap::FRunway& Rw : Map.Runways)
		for (int32 i = -4; i <= 4; ++i)
		{
			const double A = FMath::DegreesToRadians(double(Rw.Heading)), K = Rw.Length * i / 8.0;
			Block(M.At(Rw.N + FMath::Cos(A) * K, Rw.E + FMath::Sin(A) * K), 5.0 * Scale);
		}
	if (Eg) for (const AFlightEggs::FEgg& E : Eg->Eggs) if (Eg->Found.Contains(E.Id)) Block(M.At(E.Pos.X * 0.01, E.Pos.Y * 0.01), 8.0 * Scale);
	auto Name = [&](const FString& T, const FVector2D& O, float Px, const FLinearColor& C, double Off, bool bCentre = false)
	{
		const double Tw = HudText::Width(T, Px * Scale, EWeight::SemiBold), Th = Px * 0.95 * Scale;
		const FVector2D Tries[] = { FVector2D(-Tw * 0.5, 0), FVector2D(-Tw * 0.5, Off + Th * 0.4), FVector2D(Off, 0), FVector2D(-Off - Tw, 0), FVector2D(-Tw * 0.5, -Off - Th * 0.4),
			FVector2D(Off * 0.7, -Off - Th * 0.3), FVector2D(Off * 0.7, Off + Th * 0.3), FVector2D(-Off * 0.7 - Tw, -Off - Th * 0.3), FVector2D(-Off * 0.7 - Tw, Off + Th * 0.3) };
		for (int32 i = bCentre ? 0 : 1; i < UE_ARRAY_COUNT(Tries); ++i)
		{
			const FVector2D A = O + Tries[i];
			const FBox2D B(A + FVector2D(-3.0 * Scale, -Th * 0.5), A + FVector2D(Tw + 3.0 * Scale, Th * 0.5));
			if (B.Min.X < M.Min.X + 6 || B.Max.X > M.Max.X - 6 || B.Min.Y < M.Min.Y + 6 || B.Max.Y > M.Max.Y - 6) continue;
			if (Used.ContainsByPredicate([&](const FBox2D& U) { return U.Intersect(B); })) continue;
			Used.Add(B);
			Texts.Add({ T, A, Px * Scale, C });
			return;
		}
	};
	const float Big = MapPart == 0 ? 21.f : 24.f, Small = MapPart == 0 ? 17.f : 20.f;
	if (MapPart == 0) Name(TEXT("ISLA TORMENTA"), M.At(Map.FortN - 1650.0, Map.FortE), 24.f, FLinearColor(1.f, 0.55f, 0.14f), 12.0 * Scale, true);
	Name(TEXT("Flugplatz"), M.At(Map.Runways[0].N, Map.Runways[0].E), Big, White, 20.0 * Scale);
	if (MapPart == 2) Name(TEXT("Landebahn"), M.At(Map.Runways[1].N - 100.0, Map.Runways[1].E), Big, White, 14.0 * Scale, true);
	const FLinearColor RankCol[4] = { FLinearColor(0.80f, 0.84f, 0.80f), White, FLinearColor(0.30f, 0.62f, 0.78f), White };
	for (const int32 Rank : { 1, 3, 0, 2 })
		for (const FFlightMap::FPlace& Pl : Map.Places)
			if (Pl.Rank == Rank && (Rank != 3 || MapPart == 2)) Name(Pl.Name, M.At(Pl.N, Pl.E), Rank == 1 ? Big : Small, RankCol[Rank], (Rank == 3 ? 20.0 : 12.0) * Scale, Rank == 1 || Rank == 2);
	if (Eg)
		for (const AFlightEggs::FEgg& E : Eg->Eggs)
		{
			if (!Eg->Found.Contains(E.Id)) continue;
			const FVector2D O = M.At(E.Pos.X * 0.01, E.Pos.Y * 0.01);
			if (!M.Inside(O, 8.0 * Scale)) continue;
			EggDot(Pen, O, Scale);
			if (MapPart != 0) Name(E.Name, O, 17.f, FLinearColor(1.f, 0.62f, 0.30f), 11.0 * Scale);
		}
	// the own place, or the way to it at the rim if it lies outside this part
	if (bOwnIn)
	{
		Pen.Arc(Own, 24.f * Scale, 2.f * Scale, 0.f, 360.f, Fade(White, 0.75f), Fade(White, 0.75f));
		Arrow(Pen, Own, M.Dir(HeadingOf(P)), 14.f * Scale, White);
	}
	else
	{
		const FVector2D D = (Own - M.Mid).GetSafeNormal();
		const double T = FMath::Min((M.Max.X - M.Mid.X - 26.0 * Scale) / FMath::Max(FMath::Abs(D.X), 1e-6), (M.Max.Y - M.Mid.Y - 26.0 * Scale) / FMath::Max(FMath::Abs(D.Y), 1e-6));
		const FVector2D Q = M.Mid + D * T;
		Arrow(Pen, Q, D, 13.f * Scale, White);
		const FString Text = TEXT("Du, ") + Far((Me - FVector2D(M.N, M.E)).Size());
		const double Tw = HudText::Width(Text, 18.f * Scale, EWeight::SemiBold);
		Texts.Add({ Text, FVector2D(FMath::Clamp(Q.X - Tw * 0.5, M.Min.X + 10.0 * Scale, M.Max.X - Tw - 10.0 * Scale), Q.Y + (D.Y > 0.7 ? -28.0 : 28.0) * Scale), 18.f * Scale, White });
	}
	Pen.RoundFrame(Out * Scale, Out * Scale, Mw * Scale, Mh * Scale, R, FMath::Max(1.f, 1.5f * Scale), Fade(Edge, 0.5f), Fade(Edge, 0.3f));
	// scale and north
	const double Length = MapPart == 2 ? 500.0 : 2000.0;
	const FVector2D Sc((Out + 24.f) * Scale, (Out + Mh - 24.f) * Scale), Nn((Out + Mw - 34.f) * Scale, (Out + 44.f) * Scale);
	Pen.Line(Sc, Sc + FVector2D(Length / M.MPerPx, 0), Shade, 6.f * Scale);
	Pen.Line(Sc, Sc + FVector2D(Length / M.MPerPx, 0), White, 2.5f * Scale);
	Pen.Convex({ Nn + FVector2D(0, -26) * Scale, Nn + FVector2D(8, -8) * Scale, Nn + FVector2D(-8, -8) * Scale }, White);
	Pen.Flush(Canvas);
	for (const FText& T : Texts) HudText::Draw(Canvas, T.S, T.At.X, T.At.Y, T.Px, T.C, EWeight::SemiBold, 0.f, 1.5f);
	HudText::Draw(Canvas, MapPart == 2 ? TEXT("500 m") : TEXT("2 km"), Sc.X, Sc.Y - 15.f * Scale, 18.f * Scale, White, EWeight::SemiBold, 0.f, 1.f);
	HudText::Draw(Canvas, TEXT("N"), Nn.X, Nn.Y + 6.f * Scale, 22.f * Scale, White, EWeight::SemiBold, 0.5f, 1.f);

	// the column on the right: part of the map, what the signs mean, distances
	const float X = FullW - Out - SideW, In = X + 22.f, Iw = SideW - 44.f;
	Panel(X, Out, SideW, Mh, 0.92f);
	Label(TEXT("Karte"), In, Out + 38.f, 36.f, White, true);
	Fit(TEXT("Das Spiel macht so lange Pause."), In, Out + 72.f, Iw, 18.f, Dim);
	float Y = Out + 100.f;
	static const TCHAR* Parts[3] = { TEXT("Beide Inseln"), TEXT("Vulkaninsel"), TEXT("Isla Tormenta") };
	for (int32 i = 0; i < 3; ++i) { Button(Parts[i], FName(*FString::Printf(TEXT("mappart_%d"), i)), In, Y, Iw, 44.f, i == MapPart ? ELook::Chosen : ELook::Plain); Y += 50.f; }
	Y += 28.f;
	auto Caption = [&](const TCHAR* T) { Label(Capitals(T), In, Y, 16.f, Dim, true, 0.f, 0.f, 1.2f); Y += 34.f; };
	auto Line = [&](const TCHAR* T, TFunctionRef<void(const FVector2D&)> Draw)
	{
		Draw(FVector2D(In + 14.f, Y) * Scale);
		Pen.Flush(Canvas);
		Fit(T, In + 40.f, Y, Iw - 40.f, 19.f, White);
		Y += 34.f;
	};
	Caption(TEXT("Zeichen"));
	Line(TEXT("Du"), [&](const FVector2D& O) { Arrow(Pen, O, FVector2D(0, -1), 10.f * Scale, White); });
	if (P->Net && P->Net->GetPeers().Num()) Line(TEXT("Mitspieler"), [&](const FVector2D& O) { Arrow(Pen, O, FVector2D(0, -1), 10.f * Scale, Good); });
	Line(TEXT("Landebahn"), [&](const FVector2D& O)
	{
		const FVector2D D(11.0 * Scale, 0.0);
		Pen.Line(O - D * 1.1, O + D * 1.1, Shade, 10.f * Scale);
		Pen.Line(O - D, O + D, White, 6.f * Scale);
	});
	Line(TEXT("Straße"), [&](const FVector2D& O) { Pen.Line(O - FVector2D(12, 0) * Scale, O + FVector2D(12, 0) * Scale, RoadCol, 2.5f * Scale); });
	Line(TEXT("Von dir entdeckt"), [&](const FVector2D& O) { EggDot(Pen, O, Scale); });
	Y += 20.f;
	Caption(TEXT("Entfernung"));
	auto Fact = [&](const TCHAR* What, const FString& Value) { Label(What, In, Y, 19.f, Soft); Label(Value, In + Iw, Y, 20.f, White, true, 1.f); Y += 32.f; };
	Fact(TEXT("Flugplatz"), Far((FVector2D(Map.Runways[0].N, Map.Runways[0].E) - Me).Size()));
	Fact(TEXT("Isla Tormenta"), Far((FVector2D(Map.FortN, Map.FortE) - Me).Size()));
	if (Eg)
	{
		Y += 20.f;
		Caption(TEXT("Überraschungen"));
		Fact(TEXT("Entdeckt"), FString::Printf(TEXT("%d von %d"), Eg->Found.Num(), Eg->Eggs.Num()));
	}

	// always at the same place at the bottom
	Y = Out + Mh - 184.f;
	Label(Capitals(TEXT("Kleine Karte im Spiel")), In, Y, 16.f, Dim, true, 0.f, 0.f, 1.2f);
	Segments({ TEXT("Norden"), TEXT("Fahrt"), TEXT("Aus") }, TEXT("minimap_"), MiniMap, In, Y + 18.f, Iw, 42.f);
	Fit(MiniMap == 0 ? TEXT("Norden ist immer oben") : MiniMap == 1 ? TEXT("Die Fahrtrichtung ist oben") : TEXT("Wird nicht gezeigt"), In, Y + 78.f, Iw, 17.f, Dim);
	Button(Home == EPage::Start && !bKeysOnly ? TEXT("Zurück  (Esc)") : TEXT("Weiterspielen  (Esc)"), bKeysOnly ? "resume" : "back", In, Out + Mh - 76.f, Iw, 54.f, ELook::Main);
}

// ------------------------------------------------------------------ first approach ---

void AFlightHUD::DrawFortHint(ACessnaPawn* P)
{
	if (ToastCount >= 2) return;
	if (!bFortSeen && FVector::Dist2D(P->GetActorLocation(), UFortState::Centre) < 750000.0)
	{
		bFortSeen = true;
		FortHint = FortHintTime;
		SaveMapOptions();
	}
	if (FortHint <= 0.f) return;
	const float Alpha = FMath::Clamp(FMath::Min(FortHint, (FortHintTime - FortHint) * 2.f + 0.05f), 0.f, 1.f);
	FortHint -= GetWorld()->GetDeltaSeconds();
	const TCHAR* Title = TEXT("Isla Tormenta");
	const FString Sub = P->IsToy() ? TEXT("Hier langweilt sich eine Garnison. Flieg ruhig näher, sie freut sich über Besuch.")
		: P->IsJeep() || P->IsWalker() ? TEXT("Hier langweilt sich eine Garnison. Sie freut sich über Besuch: Sieh dich überall um.")
		: TEXT("Hier langweilt sich eine Garnison und freut sich über Besuch. Lande und sieh dich um.");
	const float W = FMath::Max(TextWidth(Title, 25.f, true), TextWidth(Sub, 19.f)) + 104.f, H = 76.f, X = (FullW - W) * 0.5f;
	Panel(X, ToastY, W, H, 0.84f * Alpha);
	if (Alpha > 0.5f)
	{
		FCanvasPen Pen;
		Sign(Pen, FVector2D(X + 40.f, ToastY + H * 0.5f) * Scale, 18.f * Scale, true);
		Pen.Flush(Canvas);
	}
	Label(Title, X + 78.f, ToastY + 26.f, 25.f, Fade(White, Alpha), true);
	Label(Sub, X + 78.f, ToastY + 54.f, 19.f, Fade(FLinearColor(0.80f, 0.86f, 0.94f), Alpha));
	ToastY += H + 8.f;
	++ToastCount;
}
