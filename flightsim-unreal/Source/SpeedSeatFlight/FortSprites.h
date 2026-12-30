#pragma once

#include "CoreMinimal.h"
#include "Components/PrimitiveComponent.h"
#include "FortSprites.generated.h"

/** One picture in the air (atlas T_FortFx, 8 x 4 cells, see Tools/make_fort_fx.py). */
struct FFortSprite
{
	FVector3f Pos = FVector3f::ZeroVector;      // cm, from the component
	float Half = 100.f;                         // half its width, cm
	FVector3f Axis = FVector3f::ZeroVector;     // not zero: the picture's up points along it (flames, light cones); its length is half the height in cm
	float Turn = 0.f;                           // turned round the line of sight, rad
	FLinearColor Tint = FLinearColor::White;    // colour of the smoke (0..1) and opacity
	float Cell = 0.f;                           // number of the cell, between two whole numbers both are blended
	float NextCell = -1.f;                      // what it blends to; -1 = Cell + 1
	float Heat = 0.f;                           // how brightly the fire in the picture glows
	float Glow = 0.f;                           // light of a fire nearby on the smoke
	float Soft = 60.f;                          // cm over which it fades out in front of walls and ground
	bool bMirror = false;
	bool bFlat = false;                         // lies on the ground or the water; Axis.X = half its length along Turn, 0 = round
};

/**
 * All smoke, dust, spray and lamps of the island in one draw call: written, turned to the camera and sorted from back to front on the render thread. One mesh and one
 * material for smoke, fire, sparks and water, so that they cover each other in the right order; works the same with DirectX 11 and 12.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortSprites : public UPrimitiveComponent
{
	GENERATED_BODY()
public:
	UFortSprites();
	UPROPERTY() TObjectPtr<class UMaterialInterface> Material;
	/** Takes the list for the next picture. */
	void Show(TArray<FFortSprite>&& In);

	virtual FPrimitiveSceneProxy* CreateSceneProxy() override;
	virtual FBoxSphereBounds CalcBounds(const FTransform& LocalToWorld) const override;
	virtual void GetUsedMaterials(TArray<UMaterialInterface*>& Out, bool bGetDebugMaterials = false) const override { if (Material) Out.Add(Material); }
	virtual int32 GetNumMaterials() const override { return 1; }
	virtual UMaterialInterface* GetMaterial(int32) const override { return Material; }

protected:
	virtual void SendRenderDynamicData_Concurrent() override;
	virtual void CreateRenderState_Concurrent(FRegisterComponentContext* Context) override;

private:
	TArray<FFortSprite> Next;
};
