#include "IslandBuilderLibrary.h"
#include "Landscape.h"
#include "LandscapeComponent.h"
#include "LandscapeDataAccess.h"
#include "LandscapeHeightfieldCollisionComponent.h"
#include "LandscapeInfo.h"
#include "LandscapeLayerInfoObject.h"
#include "LandscapeProxy.h"
#include "Editor.h"
#include "Engine/Texture2D.h"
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

int32 UIslandBuilderLibrary::DumpGrassHeights(ALandscape* Landscape, const FString& Path)
{
	if (!Landscape) return -1;
	TArray<uint8> Out;
	int32 Count = 0;
	for (const ULandscapeComponent* C : Landscape->LandscapeComponents)
	{
		if (!C) continue;
		const FLandscapeComponentGrassData& Data = *C->GrassData;
		const FIntPoint Base = C->GetSectionBase();
		const int32 Head[3] = { Base.X, Base.Y, Data.NumElements > 0 && Data.HeightWeightData.Num() >= Data.NumElements * 2 ? Data.NumElements : 0 };
		Out.Append(reinterpret_cast<const uint8*>(Head), sizeof(Head));
		if (Head[2]) Out.Append(Data.HeightWeightData.GetData(), Head[2] * 2);
		++Count;
	}
	return FFileHelper::SaveArrayToFile(Out, *Path) ? Count : -1;
}

int32 UIslandBuilderLibrary::DumpGrassWeights(ALandscape* Landscape, const FString& Path)
{
	if (!Landscape) return -1;
	TArray<uint8> Out;
	int32 Count = 0;
	for (const ULandscapeComponent* C : Landscape->LandscapeComponents)
	{
		if (!C) continue;
		const FLandscapeComponentGrassData& Data = *C->GrassData;
		const FIntPoint Base = C->GetSectionBase();
		const int32 Num = FMath::Max(Data.NumElements, 0);
		const int32 Head[4] = { Base.X, Base.Y, Num, Num ? Data.WeightOffsets.Num() : 0 };
		Out.Append(reinterpret_cast<const uint8*>(Head), sizeof(Head));
		++Count;
		if (!Num) continue;
		for (const TPair<FName, int32>& W : Data.WeightOffsets)
		{
			ANSICHAR Name[16] = {};
			FCStringAnsi::Strncpy(Name, TCHAR_TO_ANSI(*W.Key.ToString()), 16);
			Out.Append(reinterpret_cast<const uint8*>(Name), 16);
			Out.Append(Data.HeightWeightData.GetData() + W.Value, Num);
		}
	}
	return FFileHelper::SaveArrayToFile(Out, *Path) ? Count : -1;
}

FString UIslandBuilderLibrary::GrassFingerprint(ALandscape* Landscape)
{
	TArray<FString> Rows;
	if (Landscape) for (const ULandscapeComponent* C : Landscape->LandscapeComponents)
	{
		if (!C) continue;
		const FLandscapeComponentGrassData& Data = *C->GrassData;
		const FIntPoint Base = C->GetSectionBase();
		const int32 Num = FMath::Max(Data.NumElements, 0);
		Rows.Add(FString::Printf(TEXT("%05d %05d %d %08x"), Base.X, Base.Y, Data.NumElements, Num ? FCrc::MemCrc32(Data.HeightWeightData.GetData(), Num * 2) : 0));
		if (Num) for (const TPair<FName, int32>& W : Data.WeightOffsets)
		{
			Rows.Add(FString::Printf(TEXT("%05d %05d %s %08x"), Base.X, Base.Y, *W.Key.ToString(), FCrc::MemCrc32(Data.HeightWeightData.GetData() + W.Value, Num)));
		}
	}
	Rows.Sort();
	return FMD5::HashAnsiString(*FString::Join(Rows, TEXT("\n")));
}

// largest distance (heightmap steps) between the ground of a component and the heights its grass stands on
static int32 GrassHeightError(ULandscapeComponent* C)
{
	const FLandscapeComponentGrassData& Data = *C->GrassData;
	if (Data.NumElements == 0) return 0;      // no grass here
	if (Data.HeightWeightData.Num() < Data.NumElements * 2 || Data.NumElements < 0) return MAX_int32;      // not baked
	const uint16* Grass = reinterpret_cast<const uint16*>(Data.HeightWeightData.GetData());
	const FLandscapeComponentDataInterface Ground(C, 0, false);
	const int32 Side = C->ComponentSizeQuads + 1;
	if (Data.NumElements != Side * Side) return MAX_int32;
	int32 Worst = 0;
	for (int32 Y = 0; Y < Side; ++Y) for (int32 X = 0; X < Side; ++X)
	{
		Worst = FMath::Max(Worst, FMath::Abs(int32(Grass[Y * Side + X]) - int32(Ground.GetHeight(X, Y))));
	}
	return Worst;
}

int32 UIslandBuilderLibrary::RebuildGrass(ALandscape* Landscape, int32 Kinds)
{
	if (!Landscape) return -1;
	TArray<UTexture*> Textures;
	for (ULandscapeComponent* C : Landscape->LandscapeComponents)
	{
		if (!C) continue;
		if (UTexture2D* T = C->GetHeightmap()) Textures.AddUnique(T);
		for (UTexture2D* T : C->GetWeightmapTextures()) if (T) Textures.AddUnique(T);
	}
	// what grows where is read from the maps of the ground material: blank ones, still being built, let nothing grow at all
	for (UMaterialInterface* M : { Landscape->LandscapeMaterial.Get(), Landscape->LandscapeHoleMaterial.Get() })
	{
		TArray<UTexture*> Used;
		if (M) M->GetUsedTextures(Used);
		for (UTexture* T : Used) if (T) Textures.AddUnique(T);
	}
	int32 Waited = 0;
	for (UTexture* T : Textures) Waited += T->IsDefaultTexture() || T->HasPendingInitOrStreaming();
	UE_LOG(LogTemp, Warning, TEXT("%s: %d textures, %d still loading"), *Landscape->GetActorLabel(), Textures.Num(), Waited);
	int32 Wrong = 0;
	for (int32 Try = 0; Try < 4; ++Try)
	{
		for (UTexture* T : Textures)
		{
			if (UTexture2D* T2 = Cast<UTexture2D>(T)) T2->SetForceMipLevelsToBeResident(600.f);
			T->BlockOnAnyAsyncBuild();
			T->WaitForStreaming();
		}
		// a component keeps the size its height texture had when its render data was made: made again now that all of it is loaded
		for (ULandscapeComponent* C : Landscape->LandscapeComponents)
		{
			if (!C) continue;
			C->MarkRenderStateDirty();
			C->DoDeferredRenderUpdates_Concurrent();
		}
		Landscape->BuildGrassMaps();
		TSet<ULandscapeComponent*> Bad;
		for (ULandscapeComponent* C : Landscape->LandscapeComponents) if (C && GrassHeightError(C) > 8) Bad.Add(C);
		Wrong = Bad.Num();
int32 Worst = 0, Empty = 0, NotBaked = 0;
		for (ULandscapeComponent* C : Landscape->LandscapeComponents)
		{
			if (!C) continue;
			Empty += C->GrassData->NumElements == 0;
			NotBaked += C->GrassData->NumElements < 0;
			if (C->GrassData->NumElements > 0) Worst = FMath::Max(Worst, GrassHeightError(C));
		}
		FString List;
		TMap<FName, TPair<int32, int64>> Sum;
		for (ULandscapeComponent* C : Landscape->LandscapeComponents)
		{
			if (!C || C->GrassData->NumElements <= 0) continue;
			for (const TPair<FName, int32>& W : C->GrassData->WeightOffsets)
			{
				TPair<int32, int64>& S = Sum.FindOrAdd(W.Key);
				S.Key++;
				for (int32 i = 0; i < C->GrassData->NumElements; ++i) S.Value += C->GrassData->HeightWeightData[W.Value + i];
			}
		}
		for (const TPair<FName, TPair<int32, int64>>& S : Sum) List += FString::Printf(TEXT(" %s %d/%lld"), *S.Key.ToString(), S.Value.Key, S.Value.Value / 255);
		UE_LOG(LogTemp, Warning, TEXT("%s: kinds of grass (components/samples):%s"), *Landscape->GetActorLabel(), *List);
		UE_LOG(LogTemp, Warning, TEXT("%s: grass of %d of %d components does not stand on the ground (up to %d steps), %d have none, %d are not baked"), *Landscape->GetActorLabel(), Wrong,
			Landscape->LandscapeComponents.Num(), Worst, Empty, NotBaked);
		const bool bMissing = Sum.Num() < Kinds;
		if (!Wrong && !bMissing) break;
		if (bMissing) Wrong = Landscape->LandscapeComponents.Num();
		Landscape->FlushGrassComponents(bMissing ? nullptr : &Bad, true);
	}
	return Wrong;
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
