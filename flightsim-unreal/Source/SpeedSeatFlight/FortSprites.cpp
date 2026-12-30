#include "FortSprites.h"
#include "DynamicMeshBuilder.h"
#include "Engine/Engine.h"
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
	constexpr float Reach = 1.5e6f;      // cm: nothing of the island is farther from the component

	class FFortSpritesProxy final : public FPrimitiveSceneProxy
	{
	public:
		FFortSpritesProxy(const UFortSprites* C) : FPrimitiveSceneProxy(C), Mat(C->GetMaterial(0))
		{
			if (!Mat) Mat = UMaterial::GetDefaultMaterial(MD_Surface);
			Relevance = Mat->GetRelevance_Concurrent(GetScene().GetShaderPlatform());
			bVerifyUsedMaterials = false;
		}
		virtual SIZE_T GetTypeHash() const override { static size_t Unique; return reinterpret_cast<SIZE_T>(&Unique); }
		virtual uint32 GetMemoryFootprint() const override { return sizeof(*this) + uint32(Sprites.GetAllocatedSize()); }
		virtual FPrimitiveViewRelevance GetViewRelevance(const FSceneView* View) const override
		{
			FPrimitiveViewRelevance R;
			R.bDrawRelevance = IsShown(View) && Sprites.Num() > 0;
			R.bDynamicRelevance = true;
			R.bRenderInMainPass = ShouldRenderInMainPass();
			Relevance.SetPrimitiveViewRelevance(R);
			return R;
		}
		virtual bool CanBeOccluded() const override { return false; }

		virtual void GetDynamicMeshElements(const TArray<const FSceneView*>& Views, const FSceneViewFamily& Family, uint32 VisibilityMap, FMeshElementCollector& Collector) const override
		{
			if (!Sprites.Num()) return;
			const FVector Origin = GetLocalToWorld().GetOrigin();
			for (int32 V = 0; V < Views.Num(); ++V)
			{
				if (!(VisibilityMap & (1u << V))) continue;
				const FSceneView* View = Views[V];
				const FVector3f Eye(View->ViewMatrices.GetViewOrigin() - Origin);
				const FVector3f Ahead(View->GetViewDirection()), Right(View->GetViewRight()), Up(View->GetViewUp());
				struct FOrder { float D; int32 I; };
				TArray<FOrder, SceneRenderingAllocator> Order;
				Order.Reserve(Sprites.Num());
				for (int32 I = 0; I < Sprites.Num(); ++I)
				{
					const FFortSprite& S = Sprites[I];
					const float D = FVector3f::DotProduct(S.Pos - Eye, Ahead);
					if (D < -FMath::Max(S.Half, S.Axis.Size())) continue;      // behind the camera
					Order.Add({ D, I });
				}
				if (!Order.Num()) continue;
				Order.Sort([](const FOrder& A, const FOrder& B) { return A.D > B.D; });

				FDynamicMeshBuilder Mesh(View->GetFeatureLevel(), 4);
				TArray<FDynamicMeshVertex> Vtx;
				TArray<uint32> Idx;
				Vtx.Reserve(Order.Num() * 4);
				Idx.Reserve(Order.Num() * 6);
				for (const FOrder& O : Order)
				{
					const FFortSprite& S = Sprites[O.I];
					const FVector3f To = (S.Pos - Eye).GetSafeNormal(1e-6f, Ahead);
					FVector3f X, Y;
					if (S.bFlat)
					{
						X = FVector3f(-FMath::Sin(S.Turn), FMath::Cos(S.Turn), 0) * S.Half;
						Y = FVector3f(FMath::Cos(S.Turn), FMath::Sin(S.Turn), 0) * (S.Axis.IsZero() ? S.Half : S.Axis.X);
					}
					else if (S.Axis.IsZero())
					{
						// turned to the camera's place and upright in the world: smoke neither wheels when one looks around nor rolls with the aircraft
						const FVector3f High = FMath::Abs(To.Z) > 0.98f ? Up : FVector3f(0, 0, 1);
						FVector3f R0 = FVector3f::CrossProduct(High, To).GetSafeNormal(1e-6f, Right), U0 = FVector3f::CrossProduct(To, R0);
						const float C = FMath::Cos(S.Turn), N = FMath::Sin(S.Turn);
						X = (R0 * C + U0 * N) * S.Half;
						Y = (U0 * C - R0 * N) * S.Half;
					}
					else
					{
						Y = S.Axis;
						X = FVector3f::CrossProduct(Y, To).GetSafeNormal(1e-6f, Right) * S.Half;
						// seen from the front or behind the long side shrinks to a point: it stays at least as wide as it is
						const FVector3f Flat = Y - To * FVector3f::DotProduct(Y, To);
						const float Seen = Flat.Size();
						if (Seen < S.Half) Y = Flat.GetSafeNormal(1e-6f, Up) * S.Half;
					}
					const FVector3f Tx = X.GetSafeNormal(), Ty = Y.GetSafeNormal(), Tz = FVector3f::CrossProduct(Tx, Ty).GetSafeNormal(1e-6f, -To);
					const int32 A = FMath::FloorToInt32(S.Cell), B = S.NextCell >= 0.f ? int32(S.NextCell) : FMath::Min(A + 1, 31);
					const float Mix = S.Cell - A;
					const uint32 First = Vtx.Num();
					for (int32 K = 0; K < 4; ++K)
					{
						const float Sx = K == 1 || K == 2 ? 1.f : -1.f, Sy = K >= 2 ? 1.f : -1.f;
						FDynamicMeshVertex& W = Vtx.AddDefaulted_GetRef();
						W.Position = S.Pos + X * Sx + Y * Sy;
						W.TangentX = Tx;
						W.TangentZ = Tz;
						W.TangentZ.Vector.W = FVector3f::DotProduct(FVector3f::CrossProduct(Tz, Tx), Ty) < 0.f ? -127 : 127;
						const float U = (S.bMirror ? 0.5f - Sx * 0.492f : 0.5f + Sx * 0.492f), T = 0.5f - Sy * 0.492f;
						W.TextureCoordinate[0] = FVector2f((A % 8 + U) / 8.f, (A / 8 + T) / 4.f);
						W.TextureCoordinate[1] = FVector2f((B % 8 + U) / 8.f, (B / 8 + T) / 4.f);
						W.TextureCoordinate[2] = FVector2f(Mix, S.Heat);
						W.TextureCoordinate[3] = FVector2f(S.Glow, S.bMirror ? -S.Soft : S.Soft);
						W.Color = S.Tint.ToFColor(false);
					}
					Idx.Append({ First, First + 2, First + 1, First, First + 3, First + 2 });
				}
				Mesh.AddVertices(Vtx);
				Mesh.AddTriangles(Idx);
				Mesh.GetMesh(GetLocalToWorld(), Mat->GetRenderProxy(), SDPG_World, true, false, V, Collector);
			}
		}

		TArray<FFortSprite> Sprites;
	private:
		UMaterialInterface* Mat;
		FMaterialRelevance Relevance;
	};
}

UFortSprites::UFortSprites()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	CastShadow = false;
	bAffectDynamicIndirectLighting = false;
	bAffectDistanceFieldLighting = false;
	bReceivesDecals = false;
	SetMobility(EComponentMobility::Movable);
}

void UFortSprites::Show(TArray<FFortSprite>&& In)
{
	Next = MoveTemp(In);
	MarkRenderDynamicDataDirty();
}

FPrimitiveSceneProxy* UFortSprites::CreateSceneProxy() { return new FFortSpritesProxy(this); }

FBoxSphereBounds UFortSprites::CalcBounds(const FTransform& L) const
{
	return FBoxSphereBounds(L.GetLocation(), FVector(Reach), Reach);
}

void UFortSprites::CreateRenderState_Concurrent(FRegisterComponentContext* Context)
{
	Super::CreateRenderState_Concurrent(Context);
	SendRenderDynamicData_Concurrent();
}

void UFortSprites::SendRenderDynamicData_Concurrent()
{
	Super::SendRenderDynamicData_Concurrent();
	if (!SceneProxy) return;
	FFortSpritesProxy* P = static_cast<FFortSpritesProxy*>(SceneProxy);
	ENQUEUE_RENDER_COMMAND(FortSprites)([P, List = Next](FRHICommandListBase&) mutable { P->Sprites = MoveTemp(List); });
}
