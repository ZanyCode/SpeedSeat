#pragma once

#include "CoreMinimal.h"

class FPlayerModel;

/**
 * -bench: measures the game on a PC that has only the packaged game (Benchmark.bat). A low flight over forest and village, ten
 * fixed views, two drives through the forest and the flight once more, on Niedrig; a second pass on Mittel only if Niedrig reached
 * 50 fps. Writes one text file next to the start file and quits. Works in the Shipping build, which has no log and no stat commands.
 * No seat packets, no network, no settings are saved, no names of the PC or the user in the file.
 * -gfx=<n> start with another preset, -benchonly=<part of the scenes' names, lower case>, -benchfile=<path>: for the development PC.
 */
class FFlightBench
{
public:
	enum class EKind : uint8 { Flight, View, Jeep };
	struct FScene
	{
		FString Name, View;      // View: a line of a shot list
		EKind Kind = EKind::View;
		FVector2D Place = FVector2D::ZeroVector;      // jeep: north, east (m)
		float Heading = 0.f, Settle = 3.f, Seconds = 5.f;
		FString Variable, Value;                      // -benchvars
		bool bFastReadback = false;                   // FFlightGraphics::UnblockReadbacks
	};
	struct FResult
	{
		int32 Scene = 0, Preset = 0, Frames = 0;
		double Time = 0, Fps = 0, Low = 0, Worst = 0, Game = 0, Render = 0, Rhi = 0, Gpu = 0, Draws = 0, Tris = 0, Way = 0, Percent = 0;
	};

	/** This run is a benchmark. */
	static bool Active();
	/** Seconds since the process was started. */
	static double ProcessAge();

	FFlightBench();
	/** Once per frame with the real frame time (s); true when the scene or the pass has changed. */
	bool Frame(double Real);
	bool Finished() const { return Index >= Scenes.Num(); }
	const FScene& Scene() const { return Scenes[FMath::Clamp(Index, 0, Scenes.Num() - 1)]; }
	int32 GetPreset() const { return Preset; }
	float Time() const { return float(SceneTime); }
	/** The low flight's route follows the ground, so it can neither crash nor take another way on a slow PC. */
	void PlanRoute(TFunctionRef<float(const FVector2D&)> GroundM);
	void PlaceOnRoute(FPlayerModel& Model) const;
	/** Sets the console variable that this scene tries out and puts the last one back. */
	void ApplyVariable();
	void Write(bool bComplete) const;
	FString Progress() const;
	const FString& File() const { return Path; }

	double WayM = 0;                       // driven in this scene
	double LevelLoaded = 0, Started = 0;   // process age when the pawn's BeginPlay began and ended
	double EndTime = 0;                    // since everything is measured

private:
	void Close();
	TArray<FScene> Scenes;
	TArray<FResult> Results;
	TArray<FVector> Route;                 // north, east, height (m), every RouteStep m
	TArray<float> Times;
	FResult Sum;
	FString Path, ChangedVariable, OldValue;
	int32 Index = 0, Preset = 0, Ticks = 0;
	double SceneTime = 0, FirstFrame = 0;
	int32 Over50 = 0, Over100 = 0, Over250 = 0;
	double FirstMinute = 0, FirstMinuteWorst = 0, FirstMinuteWorstAt = 0;
	bool bSecondPass = false;
};
