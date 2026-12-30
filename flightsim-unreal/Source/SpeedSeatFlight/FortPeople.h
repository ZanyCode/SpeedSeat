#pragma once

#include "CoreMinimal.h"

class UInstancedStaticMeshComponent;

/** One cycle or pose that every figure of the garrison can show (generated: FortPeopleClips.inl). */
struct FFortClip
{
	const TCHAR* Name;
	int32 Row, Frames;
	float Rate;        // loops per second
	float Metres;      // way of one loop for a figure of scale 1; 0 = stands still
	int32 Item;        // equipment bit of what is held in this clip (mug, crate, rod ...), 0 = nothing
};

/** What one instance looks like: equipment bits and colours (negative = the figure's own). */
struct FFortLook
{
	int32 Gear = 0;
	FVector3f Skin = FVector3f(-1.f), Top = FVector3f(-1.f), Low = FVector3f(-1.f);
};

/**
 * The people of Isla Tormenta (Tools/build_fort_people.py). Every figure is one still mesh, /Game/Flight/Fort/People/SM_<name>, drawn as
 * instances; its material turns the bones in the vertex shader. So the code moves only the transforms, and tells once which clip runs:
 *
 *     UInstancedStaticMeshComponent* C = FFortPeople::Make(Actor, TEXT("soldier_a"));
 *     const int32 I = FFortPeople::Add(C, Transform, FFortPeople::RandomLook(TEXT("soldier_a"), Seed), TEXT("walk"), 1.4f);
 *     ... every frame: C->UpdateInstanceTransform(I, T, true, last?, true);      // moves 1.4 m/s along its X axis, no sliding
 *     FFortPeople::Play(C, I, TEXT("run"), 4.f);                                 // blends in 0.3 s
 *
 * What a clip needs (mug, crate, wrench, fishing rod, cards ...) appears by itself in the hands. A figure that was made without that
 * thing stands instead.
 */
struct SPEEDSEATFLIGHT_API FFortPeople
{
	static constexpr int32 NumData = 16;

	static TArrayView<const FFortClip> Clips();
	static const FFortClip* Find(const TCHAR* Clip);
	/** Names of the figures that may turn up anywhere (soldiers), and all of them. */
	static TArrayView<const TCHAR* const> Soldiers();
	static TArrayView<const TCHAR* const> Figures();
	/** One of the looks that were made for this figure (equipment, faded cloth, skin). */
	static FFortLook RandomLook(const TCHAR* Figure, int32 Seed);

	/** Instances of a figure, already set up (no collision, no distance field, culled at 700 m). Null if the mesh is missing. */
	static UInstancedStaticMeshComponent* Make(AActor* Owner, const TCHAR* Figure);
	/** Speed: m/s over the ground, < 0 = the clip's own. The phase is random unless given (0 .. 1). */
	static int32 Add(UInstancedStaticMeshComponent* C, const FTransform& World, const FFortLook& Look, const TCHAR* Clip, float Speed = -1.f, float Phase = -1.f);
	/** Another clip from now on, or another speed of the same one, without a jump. */
	static void Play(UInstancedStaticMeshComponent* C, int32 Instance, const TCHAR* Clip, float Speed = -1.f, float Phase = -1.f);
	static void SetLook(UInstancedStaticMeshComponent* C, int32 Instance, const FFortLook& Look);
};
