#pragma once

#include "CoreMinimal.h"

#include "UObject/StrongObjectPtr.h"

class UCanvas;
class UTexture2D;
struct FCanvasPen;

/**
 * The map of both islands: two small shaded pictures (/Game/Flight/Map) and coast, roads, houses and names as lines and
 * points in metres (Content/Data/map.json), both written by Tools/make_map.py. Drawn by the minimap and the large map
 * (AFlightHUD, FlightMap.cpp) and by the map in the Eurofighter's cockpit (EurofighterRig.cpp).
 */
class FFlightMap
{
public:
	static const FFlightMap& Get();

	struct FRunway { double N = 0, E = 0; float Heading = 0, Length = 0, Width = 0; };
	struct FPlace { FString Name; double N = 0, E = 0; int32 Rank = 0; };      // 0 small, 1 large, 2 water, 3 on Isla Tormenta
	TArray<FRunway> Runways;             // 0 = airfield of the volcano island, 1 = Isla Tormenta
	TArray<FPlace> Places;
	double FortN = 1500.0, FortE = 11000.0, FortSide = 5042.5;

	/** What part of the world is shown where. All screen values in pixels. */
	struct FView
	{
		FVector2D Min = FVector2D::ZeroVector, Max = FVector2D::ZeroVector;      // the frame
		FVector2D Mid = FVector2D::ZeroVector;                                   // where N, E lies on the screen
		double N = 0, E = 0, MPerPx = 10;
		float TurnDeg = 0.f;                                                     // the direction that points up

		FVector2D At(double Pn, double Pe) const
		{
			const double X = (Pe - E) / MPerPx, Y = (N - Pn) / MPerPx;
			return Mid + FVector2D(X * Cos() + Y * Sin(), -X * Sin() + Y * Cos());
		}
		/** North and east of a pixel. */
		FVector2D World(const FVector2D& P) const
		{
			const FVector2D D = (P - Mid) * MPerPx;
			return FVector2D(N - (D.X * Sin() + D.Y * Cos()), E + D.X * Cos() - D.Y * Sin());
		}
		/** Heading in the world to a direction on the screen. */
		FVector2D Dir(double HeadingDeg) const
		{
			const double A = FMath::DegreesToRadians(HeadingDeg - TurnDeg);
			return FVector2D(FMath::Sin(A), -FMath::Cos(A));
		}
		bool Inside(const FVector2D& P, double Edge = 0.0) const
		{
			return P.X >= Min.X + Edge && P.X <= Max.X - Edge && P.Y >= Min.Y + Edge && P.Y <= Max.Y - Edge;
		}
		/** What the frame can show, north and east. */
		FBox2D Seen() const
		{
			FBox2D B(ForceInit);
			for (const FVector2D& Q : { Min, FVector2D(Max.X, Min.Y), Max, FVector2D(Min.X, Max.Y) }) B += World(Q);
			return B;
		}
		double Cos() const { return FMath::Cos(FMath::DegreesToRadians(double(TurnDeg))); }
		double Sin() const { return FMath::Sin(FMath::DegreesToRadians(double(TurnDeg))); }
	};

	/** Sea and both islands inside the frame with round corners; Bright: for the dark cockpit display. */
	void DrawGround(UCanvas* Canvas, const FView& V, float Radius, float Alpha = 1.f, float Bright = 1.f) const;
	/** Coast, roads, fields of concrete and houses, as many as can be told apart; Unit = one point of the layout in pixels. */
	void AddLines(FCanvasPen& Pen, const FView& V, float Unit) const;
	/** A runway with a light border. */
	void AddRunway(FCanvasPen& Pen, const FView& V, const FRunway& R, const FLinearColor& C, float LeastPx) const;
	/** A convex area, cut at the frame. */
	static void AddShape(FCanvasPen& Pen, const FView& V, TArray<FVector2D> P, const FLinearColor& C);
	/** Cut to the frame; false = nothing left. */
	static bool Clip(const FView& V, FVector2D& A, FVector2D& B, double Edge = 0.0);

private:
	FFlightMap();
	struct FLine { int32 Kind = 0; FBox2D Box = FBox2D(ForceInit); TArray<FVector2D> P; };      // north, east; at most 17 points
	TArray<FLine> Lines;
	struct FHouse { FVector2D C[4]; };
	TArray<FHouse> Houses;
	FBox2D HouseBox = FBox2D(ForceInit);
	TArray<FBox2D> Areas;
	TStrongObjectPtr<UTexture2D> Island, Fort;
};
