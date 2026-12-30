#include "IslandBuilderLibrary.h"
#include "Landscape.h"
#include "LandscapeComponent.h"
#include "LandscapeHeightfieldCollisionComponent.h"
#include "LandscapeInfo.h"
#include "LandscapeLayerInfoObject.h"
#include "LandscapeProxy.h"
#include "Editor.h"
#include "Misc/FileHelper.h"
#include "Materials/MaterialInterface.h"
#include "ShaderCompiler.h"
#include "UObject/Linker.h"
#include "UObject/Package.h"
#include "UObject/UObjectIterator.h"

ALandscape* UIslandBuilderLibrary::CreateLandscapeFromR16(const FString& R16Path, int32 Size, FVector Location, FVector Scale, UMaterialInterface* Material)
{
	return CreateLandscapeWithHoles(R16Path, FString(), Size, Location, Scale, Material, nullptr, TEXT("Island"), -1e6f);
}

ALandscape* UIslandBuilderLibrary::CreateLandscapeWithHoles(const FString& R16Path, const FString& HolesPath, int32 Size, FVector Location, FVector Scale, UMaterialInterface* Material,
	UMaterialInterface* HoleMaterial, const FString& Label, float DropBelowM)
{
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *R16Path) || Bytes.Num() != Size * Size * 2)
	{
		UE_LOG(LogTemp, Error, TEXT("CreateLandscapeFromR16: cannot read %s or wrong size (%d bytes)"), *R16Path, Bytes.Num());
		return nullptr;
	}
	const int32 QuadsPerSection = 63;
	const int32 SectionsPerComponent = 2;
	if ((Size - 1) % (QuadsPerSection * SectionsPerComponent) != 0)
	{
		UE_LOG(LogTemp, Error, TEXT("CreateLandscapeFromR16: size %d is not n*126+1"), Size);
		return nullptr;
	}
	TArray<uint16> Heights;
	Heights.SetNumUninitialized(Size * Size);
	FMemory::Memcpy(Heights.GetData(), Bytes.GetData(), Bytes.Num());
	TArray<FLandscapeImportLayerInfo> Layers;
	if (!HolesPath.IsEmpty())
	{
		FLandscapeImportLayerInfo Holes(ALandscapeProxy::VisibilityLayer->GetLayerName());
		Holes.LayerInfo = ALandscapeProxy::VisibilityLayer;
		if (!FFileHelper::LoadFileToArray(Holes.LayerData, *HolesPath) || Holes.LayerData.Num() != Size * Size)
		{
			UE_LOG(LogTemp, Error, TEXT("CreateLandscapeWithHoles: cannot read %s or wrong size (%d bytes)"), *HolesPath, Holes.LayerData.Num());
			return nullptr;
		}
		Layers.Add(MoveTemp(Holes));
	}

	UWorld* World = GEditor->GetEditorWorldContext().World();
	ALandscape* Landscape = World->SpawnActor<ALandscape>(Location, FRotator::ZeroRotator);
	Landscape->LandscapeMaterial = Material;
	Landscape->LandscapeHoleMaterial = HoleMaterial;
	Landscape->SetActorRelativeScale3D(Scale);
	Landscape->StaticLightingLOD = 1;

	TMap<FGuid, TArray<uint16>> HeightDataPerLayers;
	HeightDataPerLayers.Add(FGuid(), MoveTemp(Heights));
	TMap<FGuid, TArray<FLandscapeImportLayerInfo>> MaterialLayerDataPerLayers;
	MaterialLayerDataPerLayers.Add(FGuid(), MoveTemp(Layers));

	Landscape->Import(FGuid::NewGuid(), 0, 0, Size - 1, Size - 1, SectionsPerComponent, QuadsPerSection,
		HeightDataPerLayers, *R16Path, MaterialLayerDataPerLayers, ELandscapeImportAlphamapType::Additive,
		TArrayView<const FLandscapeLayer>());

	if (ULandscapeInfo* Info = Landscape->GetLandscapeInfo())
	{
		Info->UpdateLayerInfoMap(Landscape);
	}
	Landscape->SetActorLabel(Label);
	Landscape->PostEditChange();
	if (!HolesPath.IsEmpty())      // Import makes the collision before the hole layer has arrived in the final weight maps
	{
		Landscape->ForceLayersFullUpdate();
		int32 WithHoles = 0;
		for (ULandscapeComponent* C : Landscape->LandscapeComponents)
		{
			ULandscapeHeightfieldCollisionComponent* Body = C ? C->GetCollisionComponent() : nullptr;
			if (!Body) continue;
			C->UpdateCollisionLayerData();
			WithHoles += Body->ComponentLayerInfos.Contains(ALandscapeProxy::VisibilityLayer);
			Body->RecreateCollision();
		}
		UE_LOG(LogTemp, Display, TEXT("%s: %d components have openings in their collision"), *Label, WithHoles);
	}
	if (DropBelowM > -1000.f)
	{
		TArray<ULandscapeComponent*> Deep;
		for (ULandscapeComponent* C : Landscape->LandscapeComponents) if (C && C->Bounds.GetBox().Max.Z < DropBelowM * 100.f) Deep.Add(C);
		for (ULandscapeComponent* C : Deep)
		{
			if (ULandscapeHeightfieldCollisionComponent* Body = C->GetCollisionComponent()) Body->DestroyComponent();
			C->DestroyComponent();
		}
		if (ULandscapeInfo* Info = Landscape->GetLandscapeInfo()) Info->UpdateLayerInfoMap(Landscape);
		UE_LOG(LogTemp, Display, TEXT("%s: %d of %d components left out below %.0f m"), *Label, Deep.Num(), Deep.Num() + Landscape->LandscapeComponents.Num(), DropBelowM);
	}
	return Landscape;
}

int32 UIslandBuilderLibrary::ShadersCompiling()
{
	return GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : 0;
}

void UIslandBuilderLibrary::ReleaseAssetFiles()
{
	FlushAsyncLoading();
	TArray<UObject*> Packages;
	for (TObjectIterator<UPackage> It; It; ++It)
	{
		if (It->GetName().StartsWith(TEXT("/Game/"))) Packages.Add(*It);
	}
	ResetLoaders(Packages);
}
