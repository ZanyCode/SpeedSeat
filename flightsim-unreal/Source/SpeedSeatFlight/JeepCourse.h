#pragma once

#include "CoreMinimal.h"
#include "Async/Future.h"
#include "MeshDescription.h"
#include "GameFramework/Actor.h"
#include "JeepCourseBake.h"
#include "JeepCourse.generated.h"

class UJeepCourseBake;
class UStaticMeshComponent;
struct FStreamableHandle;

/**
 * The jeep's playground in the dry savanna in the north of the island: heaped earth, laid over the landscape, with a start gate,
 * arrow boards and tyre stacks. The jeep starts here. It is worked out once in the editor (Bake, JeepCourseBake.h) and only loaded
 * by the game, in the background and a few parts each frame. Without those files the game works it out itself: heights a few
 * milliseconds each frame, shapes on a background task, then one part each frame.
 * Two surfaces: the wheels roll on an invisible one in the shape of FJeepCourseShape; what one sees (FJeepCourseLook) follows
 * it to a few centimetres, has levels of detail and runs out into the savanna.
 */
UCLASS()
class SPEEDSEATFLIGHT_API AJeepCourse : public AActor
{
	GENERATED_BODY()
public:
	AJeepCourse();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;
	virtual void Tick(float Dt) override;
	/** Works everything out on the spot, which takes seconds: for the test scene (Tools/dev/stages/course.py), and in the game with ssf.CourseLive 1. */
	UFUNCTION(BlueprintCallable, Category = "Course") void Build();
	/** The same into two files the game loads; needs the island's map (Content/Python/bake_course.py). Editor only. */
	UFUNCTION(BlueprintCallable, Category = "Course") bool Bake(const FString& Folder);
	/** Whoever is about to stand on the course calls this first: from here on the wheels find it. */
	static void NeedGround(const UWorld* World);

	/** Where the jeep starts: a point on the ground below it (UE, cm; the height is found by the caller's ground trace) and the heading. */
	static FVector StartUe(float ApproxHeight = 3000.f);
	static constexpr float StartHeadingDeg = 90.f;
	/** Trees stay off the whole course, grass only off what is built (UE, cm). */
	static bool KeepsClear(const FVector& Ue, bool bTree);
	/** How far the visible ground lies above (+) the one the wheels roll on: ruts and lumps (UE, cm). */
	static float SeenAbove(const FVector& Ue);

private:
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Tiles;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Props;
	UPROPERTY(Transient) TObjectPtr<UJeepCourseBake> Drive;
	UPROPERTY(Transient) TObjectPtr<UJeepCourseBake> Look3d;
	TSharedPtr<FStreamableHandle> Coming[2];
	int32 InWorld[2] = { 0, 0 };          // parts of Drive and Look3d that are in the world
	double Spent = 0.0, Longest = 0.0;  // s, for the log
	bool bToFiles = false;              // Bake: meshes that can be saved
	/** Puts parts into the world until the time is up (s); true when all are there. */
	bool ShowSome(int32 Which, double Until);
	bool Loaded(int32 Which, bool bWait);
	void ShowDrive(const FJeepCoursePiece& P);
	void ShowLook(const FJeepCoursePiece& P);
	void ShowSwarm(const FJeepCourseSwarm& S);
	/** The landscape is still the one the files were made for. */
	bool Fits() const;
	void Compose(UJeepCourseBake* D, UJeepCourseBake* L);
	/** A part that is worked out but not yet a mesh. */
	struct FRaw { TArray<FMeshDescription> Desc; TArray<float> Sizes; FVector At; UMaterialInterface* Mat; bool bDrive, bFine; float Reach; };
	TArray<FRaw> Raw;
	TArray<FJeepCourseSwarm> RawSwarms;
	void MakePiece(UJeepCourseBake* To, FRaw& R);
	/** All that is seen, into Raw and RawSwarms; no engine objects are made or loaded, so it may run on any thread. */
	void WorkOut();
	TFuture<void> Working;
	bool bLow = false, bLive = false, bWorked = false;
	int32 NextRaw = 0;
	/** Meshes and materials of the venue, loaded beforehand. */
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UObject>> Kit;
	FString KitName;
	TArray<FString> KitPaths() const;
	void FillKit(bool bLoad);
	FString KitPath(const TCHAR* Name) const;
	template <class T> T* Part(const FString& Path) const { const TObjectPtr<UObject>* O = Kit.Find(Path); return O ? Cast<T>(O->Get()) : nullptr; }
	/** One frame of working it out in the game; true when done. */
	bool LiveStep(double Until);
	void Clear();
	/** Natural ground (m) under the course on a coarse grid. */
	TArray<float> Ground;
	int32 GroundU = 0, GroundV = 0;
	/** Both take up where they stopped and return true when all points are there. */
	bool SampleGround(double Until);
	bool SampleLand(double Until);
	int32 NextGround = 0, NextLand = 0, NextTile = 0;
	float LastHeight = 25.f;
	/** One of the tiles to drive on; false when there are no more. */
	bool BuildNextTile();
	float GroundAt(float U, float V) const;
	void BuildTile(int32 U0, int32 V0, int32 Nu, int32 Nv);
	/** The landscape at its own points, as it is drawn. */
	TArray<float> Land;
	int32 LandI = 0, LandJ = 0, LandNx = 0, LandNy = 0;
	float LandAt(float U, float V) const;
	/** Heights of the visible surface, every LookCell metres. */
	TArray<float> Look;
	float LookAt(float U, float V) const;
	FVector LookNormal(float U, float V) const;
	bool TraceLandscape(const FVector& Ue, float& HeightM) const;
	void SampleLook();
	/** The hill has a mesh of its own, a point every HillCell metres; the tiles leave it out. */
	void BuildHill(class UMaterialInterface* Mat);
	/** Slides, gullies and clods of the hill above its plain shape, m: made by Tools/make_course_textures.py, kept in the baked file. */
	static float HillAt(float U, float V);
	void BuildLookTile(int32 I0, int32 J0, class UMaterialInterface* Mat);
	/** The track with its ruts; the tiles leave it out. */
	void BuildStrip(class UMaterialInterface* Mat);
	void AddPiece(TArray<FMeshDescription>& Desc, const float* Sizes, const FVector& Origin, class UMaterialInterface* Mat, bool bDrive, bool bFine, float Reach = 0.f);
	void PlaceProps();
	/** Stones, clods and tufts; For as in FJeepCourseSwarm. */
	void Dress(int32 For);
};
