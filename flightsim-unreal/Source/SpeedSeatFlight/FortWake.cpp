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
						const float Wide = L.Beam * 1.2f + 0.46f * FMath::Clamp(P.Behind, 0.f, 130.f) + 6.f;      // m; more than the foam needs, because it is moved to the waves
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

// ----------------------------------------------------------------- light of the lamps

namespace
{
	class FFortGlowProxy final : public FPrimitiveSceneProxy
	{
	public:
		FFortGlowProxy(const UFortGlow* C) : FPrimitiveSceneProxy(C), Mat(C->GetMaterial(0))
		{
			if (!Mat) Mat = UMaterial::GetDefaultMaterial(MD_Surface);
			Relevance = Mat->GetRelevance_Concurrent(GetScene().GetShaderPlatform());
			bVerifyUsedMaterials = false;
		}
		virtual SIZE_T GetTypeHash() const override { static size_t Unique; return reinterpret_cast<SIZE_T>(&Unique); }
		virtual uint32 GetMemoryFootprint() const override { return sizeof(*this) + uint32(Lamps.GetAllocatedSize()); }
		virtual FPrimitiveViewRelevance GetViewRelevance(const FSceneView* View) const override
		{
			FPrimitiveViewRelevance R;
			R.bDrawRelevance = IsShown(View) && Lamps.Num() > 0;
			R.bDynamicRelevance = true;
			R.bRenderInMainPass = ShouldRenderInMainPass();
			Relevance.SetPrimitiveViewRelevance(R);
			return R;
		}
		virtual bool CanBeOccluded() const override { return false; }

		virtual void GetDynamicMeshElements(const TArray<const FSceneView*>& Views, const FSceneViewFamily& Family, uint32 VisibilityMap, FMeshElementCollector& Collector) const override
		{
			const FMatrix ToWorld = GetLocalToWorld();
			for (int32 V = 0; V < Views.Num(); ++V)
			{
				if (!(VisibilityMap & (1u << V))) continue;
				const FVector3f Eye(ToWorld.InverseTransformPosition(Views[V]->ViewMatrices.GetViewOrigin()));
				FDynamicMeshBuilder Mesh(Views[V]->GetFeatureLevel(), 4);
				TArray<FDynamicMeshVertex> Vtx;
				TArray<uint32> Idx;
				for (const FFortGlow& L : Lamps)
				{
					const bool bCone = L.CosOut > -1.5f;
					const float Tan = bCone ? FMath::Sqrt(1.f - L.CosOut * L.CosOut) / FMath::Max(L.CosOut, 0.2f) : 1.f;
					const float Wide = bCone ? L.Radius * FMath::Min(Tan, 1.f) : L.Radius;
					FVector3f X = bCone ? L.Dir : FVector3f(1, 0, 0), Y, Z;
					X.FindBestAxisVectors(Y, Z);
					if (!Views[V]->ViewFrustum.IntersectSphere(ToWorld.TransformPosition(FVector(L.Pos)), L.Radius)) continue;
					const float X0 = bCone ? 0.f : -L.Radius, X1 = L.Radius;
					// only the far sides: they are seen from outside and from inside, and every pixel once
					const FVector3f Ax[3] = { X, Y, Z };
					const float Lo[3] = { X0, -Wide, -Wide }, Hi[3] = { X1, Wide, Wide };
					for (int32 A = 0; A < 3; ++A)
						for (int32 S = 0; S < 2; ++S)
						{
							const float At = S ? Hi[A] : Lo[A], Out = S ? 1.f : -1.f;
							const float Side = FVector3f::DotProduct(Eye - L.Pos, Ax[A]);
							if ((Side - At) * Out > 0.f) continue;      // this side looks at the eye
							const int32 B = (A + 1) % 3, C = (A + 2) % 3;
							const uint32 First = Vtx.Num();
							for (int32 K = 0; K < 4; ++K)
							{
								const FVector3f D = Ax[A] * At + Ax[B] * (K & 1 ? Hi[B] : Lo[B]) + Ax[C] * (K & 2 ? Hi[C] : Lo[C]);
								FDynamicMeshVertex& W = Vtx.AddDefaulted_GetRef();
								W.Position = L.Pos + D;
								W.TangentX = Y;
								W.TangentZ = X;
								W.TangentZ.Vector.W = 127;
								W.TextureCoordinate[0] = FVector2f(D.X, D.Y);
								W.TextureCoordinate[1] = FVector2f(D.Z, L.Candela);
								W.TextureCoordinate[2] = FVector2f(L.Radius, L.CosIn);
								W.TextureCoordinate[3] = FVector2f(L.CosOut, L.Near < 0.f ? -1.f : L.Near * L.Near);
								W.Color = L.Color.ToFColor(false);
							}
							Idx.Append({ First, First + 1, First + 3, First, First + 3, First + 2 });
						}
				}
				if (!Idx.Num()) continue;
				Mesh.AddVertices(Vtx);
				Mesh.AddTriangles(Idx);
				Mesh.GetMesh(ToWorld, Mat->GetRenderProxy(), SDPG_World, true, false, V, Collector);
			}
		}

		TArray<FFortGlow> Lamps;
	private:
		UMaterialInterface* Mat;
		FMaterialRelevance Relevance;
	};
}

UFortGlow::UFortGlow()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	CastShadow = false;
	bAffectDynamicIndirectLighting = false;
	bAffectDistanceFieldLighting = false;
	bReceivesDecals = false;
	TranslucencySortPriority = -2;      // before the foam and all smoke
	SetMobility(EComponentMobility::Movable);
}

void UFortGlow::Show(TArray<FFortGlow>&& In)
{
	Next = MoveTemp(In);
	MarkRenderDynamicDataDirty();
}

FPrimitiveSceneProxy* UFortGlow::CreateSceneProxy() { return new FFortGlowProxy(this); }

FBoxSphereBounds UFortGlow::CalcBounds(const FTransform& L) const { return FBoxSphereBounds(L.GetLocation(), FVector(1.5e6), 1.5e6); }

void UFortGlow::CreateRenderState_Concurrent(FRegisterComponentContext* Context)
{
	Super::CreateRenderState_Concurrent(Context);
	SendRenderDynamicData_Concurrent();
}

void UFortGlow::SendRenderDynamicData_Concurrent()
{
	Super::SendRenderDynamicData_Concurrent();
	if (!SceneProxy) return;
	FFortGlowProxy* P = static_cast<FFortGlowProxy*>(SceneProxy);
	ENQUEUE_RENDER_COMMAND(FortGlow)([P, List = Next](FRHICommandListBase&) mutable { P->Lamps = MoveTemp(List); });
}
