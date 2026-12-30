#include "FortWake.h"
#include "DynamicMeshBuilder.h"
#include "MaterialDomain.h"
#include "Materials/Material.h"
#include "Materials/MaterialRenderProxy.h"
#include "PrimitiveSceneProxy.h"
#include "PrimitiveViewRelevance.h"
#include "RenderingThread.h"
#include "SceneManagement.h"
#include "SceneView.h"

namespace
{
	class FFortWakeProxy final : public FPrimitiveSceneProxy
	{
	public:
		FFortWakeProxy(const UFortWake* C) : FPrimitiveSceneProxy(C), Mat(C->GetMaterial(0))
		{
			if (!Mat) Mat = UMaterial::GetDefaultMaterial(MD_Surface);
			Relevance = Mat->GetRelevance_Concurrent(GetScene().GetShaderPlatform());
			bVerifyUsedMaterials = false;
		}
		virtual SIZE_T GetTypeHash() const override { static size_t Unique; return reinterpret_cast<SIZE_T>(&Unique); }
		virtual uint32 GetMemoryFootprint() const override { return sizeof(*this) + uint32(Lines.GetAllocatedSize()); }
		virtual FPrimitiveViewRelevance GetViewRelevance(const FSceneView* View) const override
		{
			FPrimitiveViewRelevance R;
			R.bDrawRelevance = IsShown(View) && Lines.Num() > 0;
			R.bDynamicRelevance = true;
			R.bRenderInMainPass = ShouldRenderInMainPass();
			Relevance.SetPrimitiveViewRelevance(R);
			return R;
		}
		virtual bool CanBeOccluded() const override { return false; }

		virtual void GetDynamicMeshElements(const TArray<const FSceneView*>& Views, const FSceneViewFamily& Family, uint32 VisibilityMap, FMeshElementCollector& Collector) const override
		{
			for (int32 V = 0; V < Views.Num(); ++V)
			{
				if (!(VisibilityMap & (1u << V))) continue;
				FDynamicMeshBuilder Mesh(Views[V]->GetFeatureLevel(), 3);
				TArray<FDynamicMeshVertex> Vtx;
				TArray<uint32> Idx;
				for (const FFortWakeLine& L : Lines)
				{
					const uint32 First = Vtx.Num();
					for (int32 I = 0; I < L.Points.Num(); ++I)
					{
						const FFortWakeLine::FPoint& P = L.Points[I];
						// in a turn the inner edge may not reach past its middle, or the band would fold over itself
						const FFortWakeLine::FPoint& Q0 = L.Points[FMath::Max(I - 3, 0)], & Q1 = L.Points[FMath::Min(I + 3, L.Points.Num() - 1)];
						const float Turn = FVector2f::CrossProduct(Q1.Dir, Q0.Dir) / FMath::Max(Q0.Behind == Q1.Behind ? 1.f : FMath::Abs(Q1.Behind - Q0.Behind), 0.5f);      // 1/m, > 0 towards Side
						const float Wide = L.Beam * 1.2f + 0.36f * P.Behind + 4.f;      // m; more than the foam needs, because it is moved to the waves
						const FVector3f Dir(P.Dir.X, P.Dir.Y, 0), Side(-P.Dir.Y, P.Dir.X, 0);
						for (float S : { -1.f, 1.f })
						{
							FDynamicMeshVertex& W = Vtx.AddDefaulted_GetRef();
							const float Reach = S * Turn > 1e-3f ? FMath::Min(Wide, 0.85f / FMath::Abs(Turn)) : Wide;
							W.Position = FVector3f(P.Pos.X, P.Pos.Y, 0) + Side * (S * Reach * 100.f);
							W.TangentX = Dir;
							W.TangentZ = FVector3f(0, 0, 1);
							W.TangentZ.Vector.W = 127;
							W.TextureCoordinate[0] = FVector2f(P.Behind, S * Reach);
							W.TextureCoordinate[1] = FVector2f(P.Age, P.Fast);
							W.TextureCoordinate[2] = FVector2f(L.Beam, L.Length);
							W.Color = FColor::White;
						}
					}
					for (int32 I = 0; I + 1 < L.Points.Num(); ++I)
					{
						const uint32 A = First + I * 2;
						Idx.Append({ A, A + 1, A + 3, A, A + 3, A + 2 });
					}
				}
				if (!Idx.Num()) continue;
				Mesh.AddVertices(Vtx);
				Mesh.AddTriangles(Idx);
				Mesh.GetMesh(GetLocalToWorld(), Mat->GetRenderProxy(), SDPG_World, true, false, V, Collector);
			}
		}

		TArray<FFortWakeLine> Lines;
	private:
		UMaterialInterface* Mat;
		FMaterialRelevance Relevance;
	};
}

UFortWake::UFortWake()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	CastShadow = false;
	bAffectDynamicIndirectLighting = false;
	bAffectDistanceFieldLighting = false;
	bReceivesDecals = false;
	TranslucencySortPriority = -1;      // under all smoke and spray
	SetMobility(EComponentMobility::Movable);
}

void UFortWake::Show(TArray<FFortWakeLine>&& In)
{
	Next = MoveTemp(In);
	MarkRenderDynamicDataDirty();
}

FPrimitiveSceneProxy* UFortWake::CreateSceneProxy() { return new FFortWakeProxy(this); }

FBoxSphereBounds UFortWake::CalcBounds(const FTransform& L) const { return FBoxSphereBounds(L.GetLocation(), FVector(1.5e6), 1.5e6); }

void UFortWake::CreateRenderState_Concurrent(FRegisterComponentContext* Context)
{
	Super::CreateRenderState_Concurrent(Context);
	SendRenderDynamicData_Concurrent();
}

void UFortWake::SendRenderDynamicData_Concurrent()
{
	Super::SendRenderDynamicData_Concurrent();
	if (!SceneProxy) return;
	FFortWakeProxy* P = static_cast<FFortWakeProxy*>(SceneProxy);
	ENQUEUE_RENDER_COMMAND(FortWake)([P, List = Next](FRHICommandListBase&) mutable { P->Lines = MoveTemp(List); });
}
