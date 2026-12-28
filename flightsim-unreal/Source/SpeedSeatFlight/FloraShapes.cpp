#include "FloraShapes.h"
#include "Math/RandomStream.h"
#include "StaticMeshAttributes.h"

namespace
{
	using V3 = FVector3f;

	/** Draws into a mesh. UV0 = lean in the wind (cm) / 1 on petals, UV1 = red, green, UV2 = blue, glow. */
	struct FPen
	{
		FMeshDescription& D;
		FStaticMeshAttributes A;
		FPolygonGroupID G;
		FMatrix44f M = FMatrix44f::Identity;
		float Bend = 1.f;          // how soft the plant is
		float Petal = 0.f, Glow = 0.f;

		explicit FPen(FMeshDescription& Out) : D(Out), A(Out)
		{
			A.Register();
			A.GetVertexInstanceUVs().SetNumChannels(3);
			G = D.CreatePolygonGroup();
			A.GetPolygonGroupMaterialSlotNames()[G] = TEXT("Grass");
		}
		float Flex(float Z) const { return Bend * 9.f * FMath::Pow(FMath::Max(Z, 0.f) / 40.f, 1.6f); }
		void Frame(const V3& At, float Yaw = 0.f, float Pitch = 0.f)
		{
			M = FRotationMatrix44f(FRotator3f(Pitch, Yaw, 0.f)) * FTranslationMatrix44f(At);
		}
		void Home() { M = FMatrix44f::Identity; }
		FVertexInstanceID Put(const V3& P, const V3& N, const FLinearColor& C)
		{
			const V3 W = M.TransformPosition(P), Nw = V3(M.TransformVector(N)).GetSafeNormal(1e-8f, V3(0, 0, 1));
			const FVertexID V = D.CreateVertex();
			A.GetVertexPositions()[V] = W;
			const FVertexInstanceID I = D.CreateVertexInstance(V);
			A.GetVertexInstanceUVs().Set(I, 0, FVector2f(Flex(W.Z), Petal));
			A.GetVertexInstanceUVs().Set(I, 1, FVector2f(C.R, C.G));
			A.GetVertexInstanceUVs().Set(I, 2, FVector2f(C.B, Glow));
			A.GetVertexInstanceNormals()[I] = Nw;
			A.GetVertexInstanceTangents()[I] = V3::CrossProduct(FMath::Abs(Nw.Z) < 0.9f ? V3(0, 0, 1) : V3(1, 0, 0), Nw).GetSafeNormal();
			A.GetVertexInstanceBinormalSigns()[I] = 1.f;
			return I;
		}
		void Tri(FVertexInstanceID P, FVertexInstanceID Q, FVertexInstanceID R) { D.CreateTriangle(G, { P, Q, R }); }
		void Flat(const V3& P, const V3& Q, const V3& R, const FLinearColor& C, const FLinearColor& Cr)
		{
			const V3 N = V3::CrossProduct(Q - P, R - P).GetSafeNormal() * (V3::CrossProduct(Q - P, R - P).Z < 0.f ? -1.f : 1.f);
			Tri(Put(P, N, C), Put(Q, N, C), Put(R, N, Cr));
		}

		struct FLeaf
		{
			float Yaw = 0, Rise = 0.6f, Len = 10, Width = 2, Droop = 0.6f;   // Rise, Droop in rad
			float Wide = 1.f;        // where it is widest: < 1 towards the root, > 1 towards the tip
			float Blunt = 1.f;       // < 1 = round ends
			float Fold = 0.25f;      // edges stand up by this share of the width
			int32 Segs = 4;
			bool bMid = true;        // with midrib (4 triangles per piece, else 2)
			float Torn = 0.f;        // every other piece is cut in from the edge by up to this share, side veins between them, pale midrib
			FLinearColor Root = FLinearColor::Green, Tip = FLinearColor::Green;
		};
		/** Leaf, petal or strap; returns its tip. */
		V3 Leaf(const V3& From, const FLeaf& L)
		{
			const V3 Dir(FMath::Cos(L.Yaw), FMath::Sin(L.Yaw), 0), Side(-Dir.Y, Dir.X, 0);
			V3 P = From;
			FVertexInstanceID Prev[3];
			for (int32 i = 0; i <= L.Segs; ++i)
			{
				const float T = float(i) / L.Segs, E = L.Rise - L.Droop * T;
				const V3 Along = Dir * FMath::Cos(E) + V3(0, 0, FMath::Sin(E)), N = V3::CrossProduct(Along, Side);
				if (i > 0) P += Along * (L.Len / L.Segs);
				float W = 0.5f * L.Width * FMath::Pow(FMath::Max(FMath::Sin(PI * FMath::Pow(FMath::Clamp(T, 0.02f, 0.985f), L.Wide)), 0.f), L.Blunt);
				FLinearColor C = FMath::Lerp(L.Root, L.Tip, T);
				float Wl = W, Wr = W;
				if (L.Torn > 0.f && i > 0 && i < L.Segs)
				{
					const float Cut = FMath::Frac(FMath::Sin(L.Yaw * 37.f + i * 12.99f) * 4375.5f), Cut2 = FMath::Frac(FMath::Sin(L.Yaw * 71.f + i * 7.13f) * 2917.3f);
					if (i & 1) { Wl *= 1.f - L.Torn * (Cut > 0.45f ? Cut : 0.12f); Wr *= 1.f - L.Torn * (Cut2 > 0.45f ? Cut2 : 0.12f); }
					C = C * ((i & 1) ? 0.72f : 1.10f);
				}
				const V3 Up = N * (W * L.Fold);
				FVertexInstanceID Now[3] = { Put(P - Side * Wl + Up * (Wl / FMath::Max(W, 0.001f)), N - Side * L.Fold * -1.f, C), FVertexInstanceID(), Put(P + Side * Wr + Up * (Wr / FMath::Max(W, 0.001f)), N - Side * L.Fold, C) };
				if (L.bMid) Now[1] = Put(P, N, L.Torn > 0.f ? FMath::Lerp(L.Root, L.Tip, T) * FLinearColor(1.9f, 1.55f, 1.6f) : C * 0.86f);
				if (i > 0)
				{
					if (L.bMid) { Tri(Prev[0], Prev[1], Now[1]); Tri(Prev[0], Now[1], Now[0]); Tri(Prev[1], Prev[2], Now[2]); Tri(Prev[1], Now[2], Now[1]); }
					else { Tri(Prev[0], Prev[2], Now[2]); Tri(Prev[0], Now[2], Now[0]); }
				}
				for (int32 k = 0; k < 3; ++k) Prev[k] = Now[k];
			}
			return P;
		}
		/** Round stem or body along a line with the radius going from R0 to R1. */
		void Tube(const V3& P0, const V3& P1, float R0, float R1, const FLinearColor& C0, const FLinearColor& C1, int32 Sides = 3)
		{
			const V3 Z = (P1 - P0).GetSafeNormal(), X = V3::CrossProduct(FMath::Abs(Z.Z) < 0.9f ? V3(0, 0, 1) : V3(1, 0, 0), Z).GetSafeNormal(), Y = V3::CrossProduct(Z, X);
			TArray<FVertexInstanceID, TInlineAllocator<20>> I;
			for (int32 i = 0; i <= Sides; ++i)
			{
				const float W = 2.f * PI * i / Sides;
				const V3 N = X * FMath::Cos(W) + Y * FMath::Sin(W);
				I.Add(Put(P0 + N * R0, N, C0));
				I.Add(Put(P1 + N * R1, N, C1));
			}
			for (int32 i = 0; i < Sides; ++i) { Tri(I[i * 2], I[i * 2 + 2], I[i * 2 + 3]); Tri(I[i * 2], I[i * 2 + 3], I[i * 2 + 1]); }
		}
		/** Egg shape along x of the frame, stripes = second colour on every other ring. */
		void Egg(const V3& At, const V3& R, const FLinearColor& C, const FLinearColor& C2, int32 Rings = 5, int32 Sides = 6)
		{
			TArray<FVertexInstanceID> I;
			for (int32 i = 0; i <= Rings; ++i)
				for (int32 k = 0; k <= Sides; ++k)
				{
					const float U = PI * i / Rings, W = 2.f * PI * k / Sides;
					const V3 N(-FMath::Cos(U), FMath::Sin(U) * FMath::Cos(W), FMath::Sin(U) * FMath::Sin(W));
					I.Add(Put(At + N * R, N, i & 1 ? C : C2));
				}
			for (int32 i = 0; i < Rings; ++i)
				for (int32 k = 0; k < Sides; ++k)
				{
					const int32 V = i * (Sides + 1) + k;
					Tri(I[V], I[V + 1], I[V + Sides + 2]);
					Tri(I[V], I[V + Sides + 2], I[V + Sides + 1]);
				}
		}
		/** Ring of petals with a button in the middle, at the origin of the frame, looking up. */
		void Bloom(int32 N, float Len, float Width, float Rise, float Droop, const FLinearColor& In, const FLinearColor& Out, float Button, const FLinearColor& Middle, int32 Detail, float Wide = 1.35f)
		{
			Petal = 1.f;
			for (int32 i = 0; i < N; ++i)
			{
				FLeaf L;
				L.Yaw = 2.f * PI * (i + 0.13f * FMath::Sin(i * 5.1f)) / N;
				L.Rise = Rise + 0.1f * FMath::Sin(i * 2.3f); L.Droop = Droop; L.Len = Len; L.Width = Width;
				L.Wide = Wide; L.Blunt = 0.55f; L.Fold = 0.12f; L.Segs = Detail ? 2 : 4; L.bMid = Detail == 0;
				L.Root = In; L.Tip = Out;
				Leaf(V3(0, 0, 0), L);
			}
			if (Button > 0.f)
			{
				const int32 S = Detail ? 4 : 7;
				const FVertexInstanceID T = Put(V3(0, 0, Button * 0.75f), V3(0, 0, 1), Middle * 1.1f);
				FVertexInstanceID Q = Put(V3(Button, 0, 0.05f), V3(0.7f, 0, 0.7f), Middle * 0.75f);
				for (int32 i = 1; i <= S; ++i)
				{
					const float W = 2.f * PI * i / S;
					const FVertexInstanceID R = Put(V3(FMath::Cos(W) * Button, FMath::Sin(W) * Button, 0.05f), V3(FMath::Cos(W), FMath::Sin(W), 1.f), Middle * 0.75f);
					Tri(Q, R, T);
					Q = R;
				}
			}
			Petal = 0.f;
		}
	};

	const FLinearColor Green(0.055f, 0.13f, 0.022f), Dark(0.022f, 0.070f, 0.014f), Fresh(0.11f, 0.21f, 0.035f), Straw(0.33f, 0.26f, 0.12f), Brown(0.10f, 0.052f, 0.022f);
}

TArray<FloraShapes::FTop> FloraShapes::Plant(FMeshDescription& Out, int32 Kind, int32 Detail)
{
	FPen P(Out);
	FRandomStream R(900 + Kind);   // the same dice for both details, so nothing jumps
	TArray<FTop> Tops;
	auto Top = [&](const V3& At) { Tops.Add({ At, P.Flex(At.Z) }); };
	auto Rnd = [&](float A, float B) { return R.FRandRange(A, B); };
	const bool bNear = Detail == 0;
	/** Stem from the ground that leans outwards; returns its top. */
	auto Stem = [&](const V3& From, float Yaw, float Height, float Lean, float Rad, const FLinearColor& C)
	{
		const V3 Mid = From + V3(FMath::Cos(Yaw) * Lean * 0.3f, FMath::Sin(Yaw) * Lean * 0.3f, Height * 0.55f);
		const V3 End = From + V3(FMath::Cos(Yaw) * Lean, FMath::Sin(Yaw) * Lean, Height);
		if (bNear) { P.Tube(From, Mid, Rad, Rad * 0.8f, C * 0.7f, C); P.Tube(Mid, End, Rad * 0.8f, Rad * 0.6f, C, C); }
		else P.Tube(From, End, Rad * 1.5f, Rad * 1.2f, C * 0.8f, C);
		return End;
	};
	auto Leaves = [&](const V3& From, const V3& To, int32 N, float Len, float Width, const FLinearColor& C, float Rise = 0.5f, float Droop = 0.9f)
	{
		for (int32 i = 0; i < N; ++i)
		{
			FPen::FLeaf L;
			L.Yaw = i * 2.4f + Rnd(-0.3f, 0.3f); L.Rise = Rise; L.Droop = Droop; L.Wide = 0.8f; L.Blunt = 0.8f;
			const float K = Rnd(0.7f, 1.15f);
			L.Len = Len * K; L.Width = Width * K; L.Segs = bNear ? 4 : 2; L.bMid = bNear;
			L.Root = C * 0.8f; L.Tip = C * Rnd(0.95f, 1.3f);
			P.Leaf(FMath::Lerp(From, To, (i + 0.6f) / N), L);
		}
	};

	switch (Kind)
	{
	case Bidens:       // Spanish needle: white with a yellow button
		for (int32 i = 0; i < 6; ++i)
		{
			const float Yaw = i * 1.047f + Rnd(-0.4f, 0.4f), H = Rnd(27, 44);
			const V3 T = Stem(V3(Rnd(-3, 3), Rnd(-3, 3), 0), Yaw, H, Rnd(5, 13), 0.16f, Green);
			Leaves(V3(T.X * 0.2f, T.Y * 0.2f, H * 0.1f), T * 0.72f, 5, 6.5f, 2.2f, Green);
			P.Frame(T, FMath::RadiansToDegrees(Yaw), Rnd(-32, -8));
			P.Bloom(i % 3 ? 6 : 5, 1.9f, 1.45f, 0.18f, 0.35f, FLinearColor(0.72f, 0.72f, 0.62f), FLinearColor(0.86f, 0.86f, 0.82f), 0.62f, FLinearColor(0.72f, 0.36f, 0.015f), Detail);
			P.Home();
			Top(T + V3(0, 0, 0.6f));
		}
		break;
	case Porterweed:   // blue porterweed: long spikes with a few violet blossoms
		for (int32 i = 0; i < 5; ++i)
		{
			const float Yaw = i * 1.257f + Rnd(-0.4f, 0.4f), H = Rnd(18, 26), L = Rnd(15, 24);
			const V3 T = Stem(V3(0, 0, 0), Yaw, H, Rnd(4, 9), 0.2f, Green);
			Leaves(V3(0, 0, 3), T, 6, 7.5f, 3.4f, Dark * 1.5f);
			const V3 E = T + V3(FMath::Cos(Yaw) * L * 0.35f, FMath::Sin(Yaw) * L * 0.35f, L);
			P.Tube(T, E, 0.3f, 0.16f, Green, FLinearColor(0.06f, 0.09f, 0.05f), bNear ? 4 : 3);
			for (int32 k = 0; k < 7; ++k)
			{
				const float W = k * 2.2f, U = 0.42f + 0.05f * k;
				const V3 At = FMath::Lerp(T, E, U) + V3(FMath::Cos(W), FMath::Sin(W), 0) * 0.35f;
				P.Frame(At, FMath::RadiansToDegrees(W), -55.f);
				P.Bloom(5, 0.75f, 0.75f, 0.2f, 0.3f, FLinearColor(0.42f, 0.38f, 0.75f), FLinearColor(0.13f, 0.09f, 0.62f), 0.f, Green, 1);
				P.Home();
				if (k == 5) Top(At + V3(0, 0, 0.4f));
			}
		}
		break;
	case Lantana:      // shrub verbena: domes that turn from yellow to pink
		for (int32 i = 0; i < 9; ++i)
		{
			const float Yaw = i * 2.4f, H = Rnd(22, 42);
			const V3 T = Stem(V3(Rnd(-4, 4), Rnd(-4, 4), 0), Yaw, H, Rnd(6, 24), 0.32f, FLinearColor(0.09f, 0.085f, 0.035f));
			Leaves(T * 0.25f, T * 0.97f, 8, 6.5f, 3.8f, Dark * 1.7f, 0.35f, 0.7f);
			if (i % 4 == 3) continue;
			const int32 N = bNear ? 17 : 9;
			for (int32 k = 0; k < N; ++k)
			{
				const float U = FMath::Sqrt((k + 0.4f) / N), W = k * 2.399f, Tilt = U * 1.05f;
				const V3 Dir(FMath::Sin(Tilt) * FMath::Cos(W), FMath::Sin(Tilt) * FMath::Sin(W), FMath::Cos(Tilt));
				P.Frame(T + Dir * 1.9f + V3(0, 0, -0.4f), FMath::RadiansToDegrees(W), -FMath::RadiansToDegrees(Tilt));
				const FLinearColor C = U < 0.5f ? FLinearColor(0.85f, 0.42f, 0.02f) : U < 0.75f ? FLinearColor(0.85f, 0.16f, 0.03f) : FLinearColor(0.72f, 0.05f, 0.18f);
				P.Bloom(4, bNear ? 0.55f : 0.8f, bNear ? 0.6f : 0.9f, 0.1f, 0.2f, C * 1.1f, C, 0.f, Green, 1);
			}
			P.Home();
			Top(T + V3(0, 0, 1.7f));
		}
		break;
	case Turnera:      // yellow alder: five broad yellow petals
		for (int32 i = 0; i < 6; ++i)
		{
			const float Yaw = i * 1.047f + Rnd(-0.4f, 0.4f), H = Rnd(22, 36);
			const V3 T = Stem(V3(Rnd(-2, 2), Rnd(-2, 2), 0), Yaw, H, Rnd(5, 14), 0.26f, Green);
			Leaves(T * 0.2f, T * 0.98f, 8, 7.5f, 2.7f, Dark * 1.9f);
			if (i % 3 == 2) continue;
			P.Frame(T + V3(0, 0, 0.5f), FMath::RadiansToDegrees(Yaw), Rnd(-25, -5));
			P.Bloom(5, 2.5f, 2.5f, 0.65f, 0.5f, FLinearColor(0.62f, 0.26f, 0.01f), FLinearColor(0.88f, 0.62f, 0.02f), 0.35f, FLinearColor(0.55f, 0.2f, 0.01f), Detail);
			P.Home();
			Top(T + V3(0, 0, 1.4f));
		}
		break;
	case Milkweed:     // tropical milkweed, the plant of the monarch: red and orange umbels
		for (int32 i = 0; i < 4; ++i)
		{
			const float Yaw = i * 1.57f + Rnd(-0.4f, 0.4f), H = Rnd(38, 58);
			const V3 T = Stem(V3(Rnd(-3, 3), Rnd(-3, 3), 0), Yaw, H, Rnd(4, 11), 0.28f, Green);
			Leaves(T * 0.12f, T * 0.93f, 10, 9.5f, 2.1f, Green * 1.1f, 0.6f, 1.f);
			for (int32 k = 0; k < 9; ++k)
			{
				const float W = k * 2.4f, U = FMath::Sqrt((k + 0.3f) / 9.f);
				const V3 E = T + V3(FMath::Cos(W) * U * 2.6f, FMath::Sin(W) * U * 2.6f, 2.8f - U * 1.1f);
				if (bNear) P.Tube(T, E, 0.07f, 0.06f, Green, FLinearColor(0.3f, 0.06f, 0.02f));
				P.Frame(E, k * 40.f, 0.f);
				P.Bloom(5, 0.95f, 0.65f, -0.45f, -0.3f, FLinearColor(0.75f, 0.10f, 0.02f), FLinearColor(0.72f, 0.05f, 0.015f), 0.42f, FLinearColor(0.9f, 0.45f, 0.02f), 1);
				P.Home();
			}
			Top(T + V3(0, 0, 3.2f));
		}
		break;
	case Fern:
		P.Bend = 0.45f;
		for (int32 i = 0; i < 10; ++i)
		{
			const float Yaw = i * 0.6283f * 1.02f + Rnd(-0.25f, 0.25f), Len = Rnd(48, 78);
			const V3 Dir(FMath::Cos(Yaw), FMath::Sin(Yaw), 0), Side(-Dir.Y, Dir.X, 0);
			const float Rise = Rnd(0.95f, 1.3f), Droop = Rnd(1.3f, 1.8f);
			const int32 N = bNear ? 17 : 8;
			const FLinearColor C = FMath::Lerp(Green, Fresh, Rnd(0.f, 0.8f));
			V3 At(0, 0, 0);
			for (int32 k = 0; k < N; ++k)
			{
				const float T = float(k) / N, E = Rise - Droop * T;
				const V3 Along = Dir * FMath::Cos(E) + V3(0, 0, FMath::Sin(E)), Next = At + Along * (Len / N);
				if (bNear) P.Tube(At, Next, 0.22f * (1.1f - T), 0.2f * (1.f - T), C * 0.6f, C * 0.6f);
				const float W = (T < 0.12f ? 0.f : FMath::Pow(1.f - T, 0.7f)) * 13.f;
				if (W > 0.3f) for (float S : { -1.f, 1.f })
				{   // one leaflet: narrow, pointed, a little forward and hanging
					const V3 Tip = At + (Side * S + Along * 0.35f) * W - V3(0, 0, W * 0.14f);
					P.Flat(At, At + Along * (Len / N) * 0.88f, Tip, C * 0.85f, C * 1.2f);
					if (bNear) P.Flat(At + Along * (Len / N) * 0.1f, FMath::Lerp(At, Tip, 0.45f) + Along * 2.f, Tip, C * 0.9f, C * 1.2f);
				}
				At = Next;
			}
		}
		break;
	case Heliconia:    // lobster claw: paddle leaves and hanging red and yellow boats
		P.Bend = 0.10f;
		for (int32 i = 0; i < 11; ++i)
		{
			const float Yaw = i * 2.4f + Rnd(-0.3f, 0.3f), H = i < 7 ? Rnd(55, 105) : Rnd(12, 45);
			const V3 T = Stem(V3(Rnd(-9, 9), Rnd(-9, 9), 0), Yaw, H, Rnd(4, 14), 1.3f, Green * 1.1f);
			FPen::FLeaf L;
			L.Yaw = Yaw; L.Rise = Rnd(1.15f, 1.4f); L.Droop = Rnd(1.0f, 1.6f); L.Len = Rnd(62, 95); L.Width = Rnd(17, 24);
			L.Wide = 0.85f; L.Blunt = 0.55f; L.Fold = 0.3f; L.Segs = bNear ? 13 : 4; L.Torn = bNear ? 0.75f : 0.f; L.Root = Dark * 1.3f; L.Tip = i % 5 == 3 ? FMath::Lerp(Green, Straw, 0.45f) : FMath::Lerp(Green, Fresh, Rnd(0.f, 0.35f));
			P.Leaf(T, L);
		}
		for (int32 i = 0; i < 2; ++i)
		{
			const float Yaw = i * 2.8f + 0.7f, H = Rnd(82, 108);
			const V3 T = Stem(V3(i * 5.f, 0, 0), Yaw, H, 9, 0.9f, Green);
			const V3 E = T + V3(FMath::Cos(Yaw) * 9.f, FMath::Sin(Yaw) * 9.f, 30.f);
			P.Tube(T, E, 0.7f, 0.4f, FLinearColor(0.5f, 0.03f, 0.02f), FLinearColor(0.6f, 0.05f, 0.02f));
			P.Petal = 1.f;
			for (int32 k = 0; k < 7; ++k)
			{
				FPen::FLeaf L;
				L.Yaw = Yaw + 1.57f + (k & 1 ? PI : 0.f); L.Rise = 0.35f; L.Droop = -0.65f; L.Len = 15.f - k * 1.2f; L.Width = 4.6f - k * 0.35f;
				L.Wide = 0.55f; L.Blunt = 0.8f; L.Fold = 0.75f; L.Segs = bNear ? 5 : 3;
				L.Root = FLinearColor(0.66f, 0.03f, 0.02f); L.Tip = FLinearColor(0.78f, 0.36f, 0.02f);
				P.Leaf(FMath::Lerp(T, E, k / 6.5f), L);
			}
			P.Petal = 0.f;
			Top(E + V3(0, 0, 0.5f));
		}
		break;
	case Impatiens:    // low, pink, in the shade
		for (int32 i = 0; i < 9; ++i)
		{
			const float Yaw = i * 2.4f, H = Rnd(13, 25);
			const V3 T = Stem(V3(Rnd(-4, 4), Rnd(-4, 4), 0), Yaw, H, Rnd(4, 14), 0.3f, FLinearColor(0.12f, 0.10f, 0.04f));
			Leaves(T * 0.45f, T, 6, 6.f, 3.f, Dark * 1.8f, 0.3f, 0.7f);
			P.Frame(T + V3(0, 0, 1.6f), FMath::RadiansToDegrees(Yaw), Rnd(-40, -10));
			const FLinearColor C = i % 3 ? FLinearColor(0.78f, 0.09f, 0.30f) : FLinearColor(0.80f, 0.35f, 0.50f);
			P.Bloom(5, 1.9f, 2.1f, 0.12f, 0.3f, C * 0.7f, C, 0.18f, FLinearColor(0.8f, 0.7f, 0.5f), Detail);
			P.Home();
			Top(T + V3(0, 0, 2.f));
		}
		break;
	case BeachVine:    // beach morning glory: runners over the sand, round leaves, pink funnels
		P.Bend = 0.25f;
		for (int32 i = 0; i < 11; ++i)
		{
			// a mat of short runners that start anywhere in it: from one root they were a star, the few long ones rows of dashes
			static const int32 Joints[] = { 7, 5, 6, 4, 7, 5, 6, 4, 6, 5, 4 };
			float Yaw = i * 2.4f + Rnd(-0.9f, 0.9f);
			V3 At(Rnd(-42.f, 42.f), Rnd(-32.f, 32.f), 1.f);
			for (int32 k = 0; k < Joints[i]; ++k)
			{
				Yaw += Rnd(-0.8f, 0.8f);
				const float Step = Rnd(5.f, 12.f);
				const V3 Next(At.X + FMath::Cos(Yaw) * Step, At.Y + FMath::Sin(Yaw) * Step, Rnd(0.5f, 1.8f));
				P.Tube(At, Next, 0.3f, 0.28f, FLinearColor(0.16f, 0.07f, 0.035f), FLinearColor(0.15f, 0.09f, 0.035f));
				for (float S : { -1.f, 1.f })
				{
					// low, at every height and distance: leaves of one height on both sides of a runner stood in a row like a fence
					const float Ly = Yaw + S * Rnd(0.5f, 1.7f), H = Rnd(1.2f, 6.5f), Off = Rnd(1.5f, 8.f);
					if (Rnd(0.f, 1.f) < 0.18f) continue;
					const V3 Q = Next + V3(FMath::Cos(Ly) * Off, FMath::Sin(Ly) * Off, H);
					if (bNear) P.Tube(Next, Q, 0.13f, 0.12f, Fresh * 0.7f, Fresh * 0.8f);
					FPen::FLeaf L;
					L.Yaw = Ly; L.Rise = Rnd(-0.15f, 0.40f); L.Droop = 0.3f; L.Len = Rnd(5.0f, 9.0f) * (bNear ? 1.f : 1.55f); L.Width = L.Len * 1.05f; L.Wide = 1.1f; L.Blunt = 0.42f; L.Fold = 0.3f;
					L.Segs = bNear ? 5 : 3; L.bMid = bNear; L.Root = Green * Rnd(0.6f, 1.1f); L.Tip = Fresh * Rnd(0.45f, 0.85f);
					P.Leaf(Q, L);
				}
				if (k % 4 == (i & 1 ? 2 : 1))
				{
					const V3 F = Next + V3(0, 0, Rnd(6.5f, 9.f));
					P.Tube(Next, F, 0.15f, 0.25f, Fresh, FLinearColor(0.5f, 0.12f, 0.35f));
					P.Frame(F, Rnd(0, 360), Rnd(-40, 0));
					P.Bloom(6, 3.4f, 3.6f, 0.95f, 0.8f, FLinearColor(0.34f, 0.02f, 0.18f), FLinearColor(0.74f, 0.27f, 0.58f), 0.2f, FLinearColor(0.7f, 0.6f, 0.5f), Detail, 1.7f);
					P.Home();
					Top(F + V3(0, 0, 2.4f));
				}
				At = Next;
			}
		}
		break;
	case SeaOats:      // tall beach grass with drooping seed heads
		P.Bend = 0.55f;
		for (int32 i = 0; i < 34; ++i)
		{
			FPen::FLeaf L;
			L.Yaw = i * 2.4f + Rnd(-0.4f, 0.4f); L.Rise = Rnd(1.1f, 1.5f); L.Droop = Rnd(0.5f, 1.7f); L.Len = Rnd(35, 72); L.Width = bNear ? 0.95f : 1.5f; L.Wide = 0.6f; L.Blunt = 0.7f;
			L.Segs = bNear ? 6 : 3; L.bMid = false; L.Fold = 0.3f;
			L.Root = FLinearColor(0.12f, 0.15f, 0.05f); L.Tip = i % 4 ? FLinearColor(0.20f, 0.24f, 0.09f) : Straw;
			P.Leaf(V3(Rnd(-5, 5), Rnd(-5, 5), 0), L);
		}
		for (int32 i = 0; i < 5; ++i)
		{
			const float Yaw = i * 1.257f + Rnd(-0.4f, 0.4f), H = Rnd(75, 105);
			const V3 T = Stem(V3(Rnd(-3, 3), Rnd(-3, 3), 0), Yaw, H, Rnd(8, 20), 0.28f, Straw * 0.8f);
			for (int32 k = 0; k < (bNear ? 14 : 7); ++k)
			{
				FPen::FLeaf L;
				const float U = float(k) / (bNear ? 14 : 7);
				L.Yaw = Yaw + Rnd(-1.3f, 1.3f); L.Rise = -0.2f; L.Droop = 1.1f; L.Len = Rnd(3, 5); L.Width = bNear ? 1.3f : 2.2f; L.Segs = 2; L.bMid = false; L.Root = Straw * 0.9f; L.Tip = Straw * 1.2f;
				P.Leaf(FMath::Lerp(T, V3(T.X * 0.72f, T.Y * 0.72f, H * 0.78f), U), L);
			}
			Top(T);
		}
		break;
	case Tussock:      // knee-high dry grass of the savanna: arching blades, stalks with feathery seed heads above them
		P.Bend = 0.5f;
		for (int32 i = 0; i < (bNear ? 48 : 20); ++i)
		{
			FPen::FLeaf L;
			L.Yaw = i * 2.4f + Rnd(-0.4f, 0.4f); L.Rise = Rnd(0.85f, 1.5f); L.Droop = Rnd(0.6f, 2.1f); L.Len = Rnd(34, 74); L.Width = bNear ? Rnd(0.8f, 1.3f) : 2.6f; L.Wide = 0.5f; L.Blunt = 0.5f;
			L.Segs = bNear ? 6 : 3; L.bMid = false; L.Fold = 0.3f;
			L.Root = FLinearColor(0.27f, 0.215f, 0.105f); L.Tip = i % 5 ? Straw * Rnd(1.0f, 1.4f) : FLinearColor(0.27f, 0.27f, 0.12f);
			P.Leaf(V3(Rnd(-6, 6), Rnd(-6, 6), 0), L);
		}
		for (int32 i = 0; i < (bNear ? 9 : 5); ++i)
		{
			const float Yaw = i * 2.2f + Rnd(-0.4f, 0.4f), H = Rnd(62, 104);
			const V3 T = Stem(V3(Rnd(-5, 5), Rnd(-5, 5), 0), Yaw, H, Rnd(10, 34), bNear ? 0.22f : 0.34f, Straw * 1.3f);
			const int32 N = bNear ? 12 : 3;
			for (int32 k = 0; k < N; ++k)
			{
				FPen::FLeaf L;
				const float U = float(k) / N;
				L.Yaw = Yaw + Rnd(-1.5f, 1.5f); L.Rise = Rnd(0.1f, 0.9f); L.Droop = 1.3f; L.Len = (bNear ? 5.f : 9.f) * (0.6f + U); L.Width = bNear ? 0.9f : 2.6f; L.Segs = 2; L.bMid = false; L.Root = Straw; L.Tip = Straw * 1.35f;
				P.Leaf(FMath::Lerp(T, V3(T.X * 0.70f, T.Y * 0.70f, H * 0.74f), U), L);
			}
			Top(T);
		}
		break;
	case Cattail:
		P.Bend = 0.16f;
		for (int32 i = 0; i < 20; ++i)
		{
			FPen::FLeaf L;
			L.Yaw = i * 2.4f + Rnd(-0.4f, 0.4f); L.Rise = Rnd(1.35f, 1.55f); L.Droop = Rnd(0.05f, 0.55f); L.Len = Rnd(95, 175); L.Width = Rnd(1.7f, 2.5f); L.Wide = 0.55f; L.Blunt = 0.5f; L.Fold = 0.35f;
			L.Segs = bNear ? 7 : 3; L.bMid = false; L.Root = Green * 0.9f; L.Tip = i % 5 ? Fresh * 0.9f : Straw;
			P.Leaf(V3(Rnd(-11, 11), Rnd(-11, 11), -20), L);
		}
		for (int32 i = 0; i < 4; ++i)
		{
			const float Yaw = i * 1.7f, H = Rnd(125, 165);
			const V3 B(Rnd(-8, 8), Rnd(-8, 8), -20), T = Stem(B, Yaw, H, Rnd(2, 9), 0.45f, Green * 1.2f), Up = (T - B).GetSafeNormal();
			P.Tube(T, T + Up * 2.f, 0.4f, 1.25f, Brown, Brown, bNear ? 8 : 4);
			P.Tube(T + Up * 2.f, T + Up * 15.f, 1.25f, 1.2f, Brown, Brown * 1.2f, bNear ? 8 : 4);
			P.Tube(T + Up * 15.f, T + Up * 16.f, 1.2f, 0.25f, Brown * 1.3f, Straw, bNear ? 8 : 4);
			P.Tube(T + Up * 16.f, T + Up * 25.f, 0.25f, 0.12f, Straw, Straw);
			Top(T + Up * 25.f);
		}
		break;
	case SpiderLily:   // white, with long thin petals
		P.Bend = 0.35f;
		for (int32 i = 0; i < 13; ++i)
		{
			FPen::FLeaf L;
			L.Yaw = i * 2.4f; L.Rise = Rnd(1.0f, 1.4f); L.Droop = Rnd(0.9f, 1.8f); L.Len = Rnd(38, 60); L.Width = 3.6f; L.Wide = 0.9f; L.Blunt = 0.45f; L.Segs = bNear ? 6 : 3; L.bMid = bNear; L.Root = Green; L.Tip = Fresh * 0.9f;
			P.Leaf(V3(Rnd(-3, 3), Rnd(-3, 3), -4), L);
		}
		for (int32 i = 0; i < 2; ++i)
		{
			const V3 T = Stem(V3(i * 3.f, 0, -4), i * 3.f + 0.6f, Rnd(52, 62), 7, 0.6f, Green * 1.2f);
			for (int32 k = 0; k < 4; ++k)
			{
				const float W = k * 1.57f + i;
				const V3 F = T + V3(FMath::Cos(W) * 5.f, FMath::Sin(W) * 5.f, 4.5f);
				P.Tube(T, F, 0.25f, 0.3f, Fresh, FLinearColor(0.7f, 0.75f, 0.6f));
				P.Frame(F, FMath::RadiansToDegrees(W), -38.f);
				P.Bloom(6, 7.5f, 0.85f, 0.75f, 1.7f, FLinearColor(0.7f, 0.74f, 0.6f), FLinearColor(0.86f, 0.86f, 0.84f), 0.f, Green, Detail, 0.8f);
				P.Bloom(6, 2.3f, 1.9f, 0.95f, 0.2f, FLinearColor(0.75f, 0.78f, 0.65f), FLinearColor(0.88f, 0.88f, 0.86f), 0.4f, FLinearColor(0.75f, 0.5f, 0.05f), Detail, 1.7f);
				P.Home();
				if (k & 1) Top(F + V3(0, 0, 1.5f));
			}
		}
		break;
	}
	return Tops;
}

void FloraShapes::Bug(FMeshDescription& Out, int32 Kind, int32 Part)
{
	FPen P(Out);
	P.Bend = 0.f;
	const FLinearColor Black(0.012f, 0.010f, 0.009f), Pale(0.78f, 0.78f, 0.72f);
	const float S = Part == LeftWing ? -1.f : 1.f;
	/** Flat wing: outline around a centre, inner field in colour, rim in the second colour. */
	auto Wing = [&](TConstArrayView<FVector2f> Edge, const FVector2f& C, float Inner, float Z, const FLinearColor& Col, const FLinearColor& Rim, const FLinearColor& Core)
	{
		auto At = [&](const FVector2f& V) { return V3(V.X, V.Y * S, Z); };
		const V3 N(0, 0, 1);
		for (int32 i = 0; i < Edge.Num(); ++i)
		{
			const FVector2f A = Edge[i], B = Edge[(i + 1) % Edge.Num()], Ai = C + (A - C) * Inner, Bi = C + (B - C) * Inner;
			P.Tri(P.Put(At(C), N, Core), P.Put(At(Ai), N, Col), P.Put(At(Bi), N, Col));
			const FVertexInstanceID V[4] = { P.Put(At(Ai), N, Rim), P.Put(At(A), N, Rim), P.Put(At(B), N, Rim), P.Put(At(Bi), N, Rim) };
			P.Tri(V[0], V[1], V[2]);
			P.Tri(V[0], V[2], V[3]);
		}
	};
	if (Kind <= Morpho)
	{
		const float K = Kind == Morpho ? 1.45f : Kind == Monarch ? 1.05f : 0.75f;   // half span about 5 cm at 1
		const FLinearColor Col = Kind == Monarch ? FLinearColor(0.80f, 0.20f, 0.012f) : Kind == Sulphur ? FLinearColor(0.86f, 0.70f, 0.04f) : Kind == White ? FLinearColor(0.82f, 0.82f, 0.76f) : FLinearColor(0.015f, 0.16f, 0.80f);
		const FLinearColor Rim = Kind == Monarch || Kind == Morpho ? Black : Kind == Sulphur ? FLinearColor(0.80f, 0.55f, 0.03f) : FLinearColor(0.35f, 0.33f, 0.28f);
		if (Part == Body)
		{
			const FLinearColor B = Kind == White || Kind == Sulphur ? FLinearColor(0.16f, 0.14f, 0.09f) : Black;
			P.Egg(V3(0.35f, 0, 0) * K, V3(0.75f, 0.24f, 0.24f) * K, B, B * 1.5f, 5, 5);
			P.Egg(V3(-1.1f, 0, -0.05f) * K, V3(1.05f, 0.17f, 0.17f) * K, B, B * 1.5f, 5, 5);
			P.Egg(V3(1.15f, 0, 0.05f) * K, V3(0.22f, 0.2f, 0.2f) * K, B, B, 4, 5);
			for (float Y : { -1.f, 1.f }) P.Tube(V3(1.25f, 0.06f * Y, 0.15f) * K, V3(2.3f, 0.75f * Y, 0.7f) * K, 0.025f * K, 0.045f * K, B, B);
			return;
		}
		TArray<FVector2f> Fore = { { 0.75f, 0.1f }, { 1.7f, 1.6f }, { 2.45f, 3.5f }, { 2.35f, 4.7f }, { 1.6f, 4.85f }, { 0.85f, 4.0f }, { 0.25f, 3.3f }, { -0.25f, 2.6f }, { -0.1f, 0.1f } };
		TArray<FVector2f> Hind = { { 0.15f, 0.1f }, { -0.05f, 2.4f }, { -0.7f, 3.25f }, { -1.7f, 3.2f }, { -2.5f, 2.4f }, { -2.75f, 1.4f }, { -2.2f, 0.5f }, { -0.9f, 0.1f } };
		for (FVector2f& V : Fore) V *= K;
		for (FVector2f& V : Hind) V *= K;
		const float In = Kind == Monarch || Kind == Morpho ? 0.78f : 0.92f;
		const FVector2f Cf = FVector2f(0.95f, 2.3f) * K, Ch = FVector2f(-1.1f, 1.6f) * K;
		Wing(Hind, Ch, In, -0.03f, Col * 0.9f, Rim, Col);
		Wing(Fore, Cf, In, 0.03f, Col, Rim, Col * 1.05f);
		if (Kind == Monarch)
		{   // black veins and white dots on the rim, on both sides
			for (float Z : { -0.05f, 0.05f })
			{
				for (int32 i = 2; i < 8; ++i)
				{
					const FVector2f E = Cf + (Fore[i] - Cf) * 0.8f, O(0.3f * K, 0.4f * K), W = FVector2f(-(E - O).Y, (E - O).X).GetSafeNormal() * 0.05f * K;
					P.Flat(V3(O.X, O.Y * S, Z), V3(E.X + W.X, (E.Y + W.Y) * S, Z), V3(E.X - W.X, (E.Y - W.Y) * S, Z), Rim, Rim);
				}
				for (int32 i = 2; i < 7; ++i)
					for (float U : { 0.25f, 0.75f })
					{
						const FVector2f E = Cf + (FMath::Lerp(Fore[i], Fore[i + 1], U) - Cf) * 0.9f;
						const float Q = 0.09f * K;
						P.Flat(V3(E.X - Q, E.Y * S, Z * 1.2f), V3(E.X + Q, (E.Y - Q) * S, Z * 1.2f), V3(E.X + Q, (E.Y + Q) * S, Z * 1.2f), Pale, Pale);
					}
			}
		}
		return;
	}
	if (Kind == DragonRed || Kind == DragonBlue)
	{
		const FLinearColor Col = Kind == DragonRed ? FLinearColor(0.62f, 0.03f, 0.015f) : FLinearColor(0.03f, 0.22f, 0.50f);
		if (Part == Body)
		{
			P.Egg(V3(0.6f, 0, 0), V3(0.85f, 0.38f, 0.42f), Col * 0.7f, Col * 0.4f);
			P.Egg(V3(1.6f, 0, 0.08f), V3(0.36f, 0.46f, 0.36f), FLinearColor(0.10f, 0.05f, 0.03f), FLinearColor(0.05f, 0.03f, 0.02f), 4, 6);
			for (int32 i = 0; i < 6; ++i)   // long abdomen in rings
				P.Tube(V3(-0.1f - i * 0.72f, 0, 0), V3(-0.1f - (i + 0.94f) * 0.72f, 0, 0), 0.24f - i * 0.02f, 0.22f - i * 0.02f, Col, Col * (i & 1 ? 0.5f : 0.75f), 5);
			return;
		}
		// glassy wings: thin veins only, the air between them stays open
		const FLinearColor Vein(0.10f, 0.09f, 0.08f), Glass(0.34f, 0.36f, 0.38f);
		for (float X : { 0.75f, 0.1f })
		{
			const float L = X > 0.5f ? 4.3f : 4.0f, B = X > 0.5f ? 0.55f : -0.35f;
			auto Bar = [&](const FVector2f& From, const FVector2f& To, float W, const FLinearColor& C)
			{
				const FVector2f N = FVector2f(-(To - From).Y, (To - From).X).GetSafeNormal() * W;
				const V3 Q[4] = { V3(From.X - N.X, (From.Y - N.Y) * S, 0.2f), V3(From.X + N.X, (From.Y + N.Y) * S, 0.2f), V3(To.X + N.X, (To.Y + N.Y) * S, 0.2f), V3(To.X - N.X, (To.Y - N.Y) * S, 0.2f) };
				P.Flat(Q[0], Q[1], Q[2], C, C);
				P.Flat(Q[0], Q[2], Q[3], C, C);
			};
			const FVector2f A(X, 0.15f), T(X + B, L), M(X + B - 0.75f, L * 0.7f), R(X - 0.45f, 0.5f);
			Bar(A, T, 0.045f, Vein); Bar(T, M, 0.03f, Vein); Bar(M, R, 0.03f, Vein); Bar(A, FMath::Lerp(T, M, 0.5f), 0.03f, Glass);
			for (int32 i = 1; i < 7; ++i) Bar(FMath::Lerp(A, T, i / 7.f), FMath::Lerp(R, M, FMath::Min(i / 6.f, 1.f)), 0.022f, Glass);
			Bar(FMath::Lerp(A, T, 0.86f), FMath::Lerp(A, T, 0.93f), 0.09f, Black);
		}
		return;
	}
	if (Kind == Bee)
	{
		if (Part == Body)
		{
			const FLinearColor Gold(0.50f, 0.24f, 0.03f);
			P.Egg(V3(0.25f, 0, 0), V3(0.38f, 0.32f, 0.32f), Gold * 0.8f, Gold * 0.5f, 4, 6);
			P.Egg(V3(-0.5f, 0, -0.05f), V3(0.62f, 0.3f, 0.3f), Gold, Black, 7, 6);
			P.Egg(V3(0.72f, 0, -0.04f), V3(0.18f, 0.2f, 0.2f), Black, Black, 4, 5);
			return;
		}
		Wing(TArray<FVector2f>{ { 0.35f, 0.15f }, { 0.4f, 0.75f }, { 0.1f, 1.15f }, { -0.25f, 0.95f }, { -0.1f, 0.3f } }, FVector2f(0.1f, 0.65f), 0.9f, 0.25f, FLinearColor(0.42f, 0.42f, 0.40f), FLinearColor(0.2f, 0.18f, 0.14f), FLinearColor(0.45f, 0.45f, 0.43f));
		return;
	}
	// firefly: a dark beetle with a shining tail
	if (Part == Body)
	{
		P.Egg(V3(0.25f, 0, 0), V3(0.5f, 0.22f, 0.18f), Black * 2.f, FLinearColor(0.2f, 0.05f, 0.02f), 4, 5);
		P.Glow = 1.f;
		P.Egg(V3(-0.4f, 0, -0.02f), V3(0.34f, 0.24f, 0.2f), FLinearColor(0.62f, 0.85f, 0.12f), FLinearColor(0.62f, 0.85f, 0.12f), 4, 6);
		P.Glow = 0.f;
	}
	else P.Flat(V3(0.3f, 0.1f * S, 0.15f), V3(-0.2f, 0.95f * S, 0.2f), V3(-0.5f, 0.4f * S, 0.15f), FLinearColor(0.1f, 0.09f, 0.07f), FLinearColor(0.1f, 0.09f, 0.07f));
}
