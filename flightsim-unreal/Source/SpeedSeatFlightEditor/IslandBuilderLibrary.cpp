#include "IslandBuilderLibrary.h"
#include "Landscape.h"
#include "LandscapeInfo.h"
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

	UWorld* World = GEditor->GetEditorWorldContext().World();
	ALandscape* Landscape = World->SpawnActor<ALandscape>(Location, FRotator::ZeroRotator);
	Landscape->LandscapeMaterial = Material;
	Landscape->SetActorRelativeScale3D(Scale);
	Landscape->StaticLightingLOD = 1;

	TMap<FGuid, TArray<uint16>> HeightDataPerLayers;
	HeightDataPerLayers.Add(FGuid(), MoveTemp(Heights));
	TMap<FGuid, TArray<FLandscapeImportLayerInfo>> MaterialLayerDataPerLayers;
	MaterialLayerDataPerLayers.Add(FGuid(), TArray<FLandscapeImportLayerInfo>());

	Landscape->Import(FGuid::NewGuid(), 0, 0, Size - 1, Size - 1, SectionsPerComponent, QuadsPerSection,
		HeightDataPerLayers, *R16Path, MaterialLayerDataPerLayers, ELandscapeImportAlphamapType::Additive,
		TArrayView<const FLandscapeLayer>());

	if (ULandscapeInfo* Info = Landscape->GetLandscapeInfo())
	{
		Info->UpdateLayerInfoMap(Landscape);
	}
	Landscape->SetActorLabel(TEXT("Island"));
	Landscape->PostEditChange();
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
