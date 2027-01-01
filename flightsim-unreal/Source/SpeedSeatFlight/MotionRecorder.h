#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraTypes.h"
#include <atomic>

class UWorld;

/**
 * Writes every single frame of short clips as lossless pictures (0000.png, 0001.png, ... and frames.csv per clip), for
 * Tools/dev/motion_check.py: flicker, boiling grain, pop-in and ghosting do not show in single screenshots.
 * The whole run uses a fixed time step of 1/60 s, so temporal filters, clouds, wind and physics see what they see at 60 fps, however
 * long the pictures take. Between the clips the game waits to be no faster than real time, so that streaming gets its usual time.
 *
 * -motiondir=<folder>   switches it on.
 *   with -shotlist=<file>: the scenes of MotionRun.cpp.
 *   without: clips out of any other run (-tour, -fortpilot, -campaigntour, -autopilot, ...), with the game's own cameras:
 *   -motionat=12,30.5 (seconds of game time) or -motionevery=<s>, -motionframes=90, -motionhud (keeps the displays).
 *   -motionfor=<s>: quits then.
 *
 * -hitchlog=<file>      (without -motiondir) real frame times of any run: every frame over 50 ms with time and place, and one line per 10 s.
 */
class FMotionRecorder
{
public:
	/** Null when the command line asks for neither. */
	static TUniquePtr<FMotionRecorder> Create();
	~FMotionRecorder();

	/** Once per frame, before the game moves anything. */
	void Tick(UWorld* World, const FString& Where);
	/** The next Frames frames become the clip of this name; this frame is the first. */
	void Start(const FString& Name, int32 Frames);
	bool IsRecording() const { return Left > 0; }
	bool Pictures() const { return !Dir.IsEmpty(); }
	bool ShowHud() const { return bHud; }
	/** Nothing recorded for this many seconds of game time and of real time. */
	double RealSinceClip() const;
	void Finish();

	static constexpr double Step = 1.0 / 60.0;

private:
	void Frame(int32 W, int32 H, const TArray<FColor>& Pixels);
	void CloseClip();
	void Hitches(const FString& Where);

	FString Dir, Clip, Rows, HitchFile, HitchText;
	TArray<float> At;
	float Every = 0.f, Until = 0.f;
	int32 BurstFrames = 90, Left = 0, Number = 0, Bursts = 0;
	bool bHud = false;
	double Time = 0, LastReal = 0, ClipEnd = 0;
	TArray<float> Window;      // real frame times of the last 10 s
	double Total = 0;
	TWeakObjectPtr<UWorld> World;
	FDelegateHandle Handle;
	std::atomic<int32> Pending { 0 };
};
