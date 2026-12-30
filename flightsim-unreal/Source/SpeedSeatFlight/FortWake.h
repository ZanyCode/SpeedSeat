#pragma once

#include "CoreMinimal.h"
#include "Components/PrimitiveComponent.h"
#include "FortWake.generated.h"

/** The way a boat has come: from the bow backwards. */
struct FFortWakeLine
{
	struct FPoint { FVector2f Pos, Dir; float Behind, Age, Fast; };      // cm from the component, m behind the bow, s, 0 .. 1.3
	TArray<FPoint> Points;
	float Beam = 4.f, Length = 15.f;      // m
};

/**
 * Bow wave, churned water and dissolving lace behind boats: one flat band along the way of each boat. Its material (M_FortWake, Content/Python/import_fort_fx.py) finds for
 * every pixel the point of the sea that is really seen there and draws the foam on it, so it lies in the waves and is never cut off by them.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortWake : public UPrimitiveComponent
{
	GENERATED_BODY()
public:
	UFortWake();
	UPROPERTY() TObjectPtr<class UMaterialInterface> Material;
	void Show(TArray<FFortWakeLine>&& In);

	virtual FPrimitiveSceneProxy* CreateSceneProxy() override;
	virtual FBoxSphereBounds CalcBounds(const FTransform& LocalToWorld) const override;
	virtual void GetUsedMaterials(TArray<UMaterialInterface*>& Out, bool bGetDebugMaterials = false) const override { if (Material) Out.Add(Material); }
	virtual int32 GetNumMaterials() const override { return 1; }
	virtual UMaterialInterface* GetMaterial(int32) const override { return Material; }

protected:
	virtual void SendRenderDynamicData_Concurrent() override;
	virtual void CreateRenderState_Concurrent(FRegisterComponentContext* Context) override;

private:
	TArray<FFortWakeLine> Next;
};
