// The life on Isla Tormenta (FortLife.h): shows what FFlTraffic, FFlCrowd and FFlGuide work out on another thread.
#include "FortLife.h"

#include "CessnaPawn.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "FlightDayNight.h"
#include "FortEffects.h"
#include "FootFight.h"
#include "FortLevel.h"
#include "FortLifeRun.h"
#include "FortPeople.h"
#include "FortSound.h"
#include "FortState.h"
#include "Kismet/GameplayStatics.h"
#include "LandscapeProxy.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Compression.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "HAL/IConsoleManager.h"
#include "ProceduralMeshComponent.h"

DECLARE_STATS_GROUP(TEXT("FortLife"), STATGROUP_FortLife, STATCAT_Advanced);
DECLARE_CYCLE_STAT(TEXT("Show"), STAT_FortLifeShow, STATGROUP_FortLife);

namespace
{
	constexpr double Reach = 600000.0;          // cm: further away nothing happens at all
	constexpr double PeopleReach = 75000.0;     // a little more than they are drawn
	constexpr int32 GuideKey = 60, BoatKey = 61;
	const TCHAR* Folder = TEXT("/Game/Flight/Fort/Vehicles/");

	FVector World(const FFlVec& P) { return UFortState::Centre + FVector(P.X, P.Y, P.Z) * 100.0; }
	FFlVec Local(const FVector& W) { const FVector D = (W - UFortState::Centre) * 0.01; return { D.X, D.Y, D.Z }; }

	/** FFortPeople::Find gives the first clip for a name it does not know, so this looks in the table itself. */
	bool HasClip(const TCHAR* Name)
	{
		for (const FFortClip& K : FFortPeople::Clips()) if (FCString::Stricmp(K.Name, Name) == 0) return true;
		return false;
	}

	/** The names the crowd uses -> what the figures can do. */
	constexpr double DriverReach = 20000.0, WheelReach = 62000.0, BodyCull = 150000.0;      // cm; wheels are less than two pixels high from there on

	const TCHAR* ClipOf(const FFlPerson& Q, float Clock, bool bGuiding)
	{
		// nobody does the same for ever, and neighbours do different things
		auto Turns = [&Q, Clock](TArrayView<const TCHAR* const> L) { return L[(uint32(Q.Seed) * 7u + uint32((Clock + Q.Seed * 2.7f) / (13.f + Q.Seed % 7))) % uint32(L.Num())]; };
		const char* C = Q.Clip;
		auto Is = [C](const char* N) { return FCStringAnsi::Strcmp(C, N) == 0; };
		if (Is("walk")) return TEXT("walk");
		if (Is("run"))      // long strides after the ball, otherwise two kinds of jog
		{
			static const bool bNew = HasClip(TEXT("run_easy")) && HasClip(TEXT("run_fast"));
			static const bool bPan = HasClip(TEXT("run_pan"));
			if (bPan && Q.Role == "cook") return TEXT("run_pan");      // the pan comes along
			return !bNew ? TEXT("run") : Q.ClipSpeed > 3.9f ? TEXT("run_fast") : Q.Seed % 2 ? TEXT("run_easy") : TEXT("run");
		}
		static const bool bTable = HasClip(TEXT("table")), bMug = HasClip(TEXT("mug_table"));
		const TCHAR* const Elbows = bTable ? TEXT("table") : TEXT("sit");
		const TCHAR* const Cup = bMug ? TEXT("mug_table") : Elbows;
		if (Is("table")) return Turns(MakeArrayView<const TCHAR* const>({ Cup, TEXT("sit_talk"), Elbows, Cup }));
		if (Is("march")) return TEXT("march");
		if (Is("carry_walk")) return TEXT("carry_walk");
		if (Is("salute")) return TEXT("salute");
		if (Is("wave")) return Q.Seed % 3 ? TEXT("wave") : TEXT("welcome");
		if (Is("look_up")) return Q.Seed % 3 ? TEXT("look_up") : TEXT("point_up");
		if (Is("talk")) { static const TCHAR* const L[] = { TEXT("talk"), TEXT("listen"), TEXT("smoke"), TEXT("talk"), TEXT("mug"), TEXT("listen"), TEXT("talk") }; const TCHAR* R = Turns(L); return HasClip(R) ? R : TEXT("talk"); }
		if (Is("cheer")) { static const TCHAR* const L[] = { TEXT("cheer"), TEXT("cheer"), TEXT("talk"), TEXT("mug"), TEXT("listen") }; return Turns(L); }
		if (Is("queue")) { static const TCHAR* const L[] = { TEXT("tray"), TEXT("tray"), TEXT("talk"), TEXT("tray"), TEXT("listen") }; const TCHAR* R = Turns(L); return HasClip(R) ? R : TEXT("stand"); }
		if (Is("signal") && !bGuiding) return Turns(MakeArrayView<const TCHAR* const>({ TEXT("pockets"), TEXT("stand") }));
		// clips by their own name, and what stands in for one that a figure does not have
		static const struct { const char* Name; const TCHAR* Clip; const TCHAR* Else; } Own[] = {
			{ "check", TEXT("check"), TEXT("clipboard") }, { "wave_through", TEXT("wave_through"), TEXT("welcome") }, { "engine", TEXT("engine"), TEXT("work") }, { "lean_wall", TEXT("lean_wall"), TEXT("lean") },
			{ "smoke", TEXT("smoke"), TEXT("pockets") }, { "hose", TEXT("hose"), TEXT("work") }, { "work", TEXT("work"), TEXT("stand") }, { "bench", TEXT("bench"), TEXT("work") }, { "signal", TEXT("marshal"), TEXT("welcome") }, { "guide", TEXT("marshal"), TEXT("welcome") }, { "rope", TEXT("rope"), TEXT("hose") }, { "pass", TEXT("pass"), TEXT("talk") }, { "clipboard", TEXT("clipboard"), TEXT("stand") },
			{ "point", TEXT("point_up"), TEXT("talk") }, { "listen", TEXT("listen"), TEXT("stand") }, { "kneel", TEXT("kneel"), TEXT("work") }, { "eat", TEXT("eat"), TEXT("sit") }, { "cards", TEXT("cards"), TEXT("sit_talk") } };
		if ((Is("eat") || Is("cards")) && !FFlCrowd::CanDo(Q.Figure, C)) return Turns(MakeArrayView<const TCHAR* const>({ Cup, TEXT("sit_talk"), Cup, Elbows }));
		if (Is("clipboard") && !FFlCrowd::CanDo(Q.Figure, C)) return TEXT("listen");
		for (const auto& O : Own) if (Is(O.Name)) return HasClip(O.Clip) ? O.Clip : O.Else;
		if (Is("fish")) return TEXT("fish");
		if (Is("sit") || Is("sit_talk")) return Q.Seed % 2 ? TEXT("sit") : TEXT("sit_talk");
		if (Q.State == FFlPerson::Playing) return Q.Slot / 2 == 4 && HasClip(TEXT("keeper")) ? TEXT("keeper") : TEXT("stand");
		if (Q.Role == "guard") { static const TCHAR* const L[] = { TEXT("guard"), TEXT("listen"), TEXT("guard"), TEXT("guard"), TEXT("pockets") }; return Q.Check >= 0 ? TEXT("stand") : Turns(L); }
		if (Is("dance")) return HasClip(TEXT("dance")) ? TEXT("dance") : TEXT("cheer");
		if (Is("arms")) return TEXT("welcome");
		if (Is("hurray")) return TEXT("cheer");
		if (Q.Role == "officer" && !Is("flag")) return Q.Seed % 2 ? TEXT("clipboard") : TEXT("binoculars");
		if (Is("flag")) { static const bool bFlag = HasClip(TEXT("flag")); return bFlag ? TEXT("flag") : TEXT("wave"); }
		static const TCHAR* const Idle[] = { TEXT("pockets"), TEXT("listen"), TEXT("mug") };
		return Q.State == FFlPerson::Staying ? Turns(Idle) : TEXT("stand");
	}

	/** What they say, by what they do. */
	FString Line(const FFlPerson& Q, float Hour, bool bJeep, FRandomStream& R)
	{
		static const TCHAR* const Guard[] = {
			TEXT("Halt! Wer ... ach, du bist's. Schranke ist offen."),
			TEXT("Ausweis? Hab ich auch keinen dabei. Weitergehen."),
			TEXT("Seit sechs Stunden kein Mensch. Dann du. Heute ist was los!"),
			TEXT("Du kannst überall hin. Nur nicht in die Küche, die Köchin versteht keinen Spaß."),
			TEXT("Ich bewache diese Schranke. Die Schranke bewacht mich. Es ist ein gutes Verhältnis."),
			TEXT("Parole? »Kokosnuss«. Nicht weitersagen.") };
		static const TCHAR* const Patrol[] = {
			TEXT("Runde vierhundertzwölf. Alles ruhig, bis auf die Krabben."),
			TEXT("Der Zaun steht noch. Haben wir gestern auch schon gemeldet."),
			TEXT("Wir laufen hier im Kreis. Dienstlich."),
			TEXT("Hast du ein Huhn gesehen? Braun, ungefähr so groß, sehr schlau.") };
		static const TCHAR* const Mechanic[] = {
			TEXT("Der Lastwagen läuft wieder. Eine Schraube ist übrig. Willst du sie?"),
			TEXT("Schöner Flieger! Darf ich mal ... nein? Schade."),
			TEXT("Das Geräusch ist normal. Das andere Geräusch macht mir Sorgen."),
			TEXT("Klebeband ist aus. Damit ist die Wartung für heute beendet."),
			TEXT("Im Berg steht etwas unter einer Plane. Sieht aus wie ein Sitz mit Motoren. Ich hab nichts gesagt.") };
		static const TCHAR* const Docker[] = {
			TEXT("Vierzig Kisten Ananas. Bestellt waren vier."),
			TEXT("Vorsicht, der Kran schwenkt. Der Kranführer übt noch."),
			TEXT("Heute beißen sie nicht. Morgen auch nicht. Aber die Aussicht!"),
			TEXT("Das U-Boot? Welches U-Boot?") };
		static const TCHAR* const Officer[] = {
			TEXT("Auf dem Radar warst du ein Pelikan. Glückwunsch zur Tarnung."),
			TEXT("Von hier oben sieht man bei klarem Wetter bis zum Frühstück."),
			TEXT("Gute Landung. Ich habe schon schlechtere gesehen. Meine zum Beispiel.") };
		static const TCHAR* const Soldier[] = {
			TEXT("Ah, Besuch! Endlich jemand, der die Witze noch nicht kennt."),
			TEXT("Um halb fünf ist Fußball. Uns fehlt noch ein Torwart."),
			TEXT("Heute gibt es Fischeintopf. Gestern auch. Morgen: Überraschung mit Fisch."),
			TEXT("Der General ist im Urlaub. Seit drei Jahren."),
			TEXT("Wenn du in den Berg gehst: Licht aus, wenn du rausgehst. Strom ist teuer."),
			TEXT("Der blaue Knopf unten im Bunker macht gar nichts. Drück ihn ruhig."),
			TEXT("Hast du Post dabei? Nein? Dann eben Schokolade?") };
		if (bJeep && R.FRand() < 0.3f) return TEXT("Schöner Jeep! Hat meiner auch gemacht, bevor er das Geräusch gemacht hat.");
		if ((Hour < 6.f || Hour > 22.f) && R.FRand() < 0.5f) return R.FRand() < 0.5f ? TEXT("Psst! Die anderen schlafen schon.") : TEXT("Um diese Zeit ist hier nur noch der Generator wach. Und ich.");
		if (Hour < 9.f && R.FRand() < 0.25f) return TEXT("Morgen! Kaffee steht in der Kantine. Er kann auch von alleine laufen.");
		if (Hour > 19.f && R.FRand() < 0.3f) return TEXT("Setz dich zu uns ans Feuer! Aber nicht auf die Gitarre.");
		auto Pick = [&R](TArrayView<const TCHAR* const> L) { return FString(L[R.RandHelper(L.Num())]); };
		if (Q.State == FFlPerson::Playing) return TEXT("Abseits! Oder? Hier weiß das keiner so genau.");
		if (Q.Role == "guard") return Pick(Guard);
		if (Q.Role == "patrol") return Pick(Patrol);
		if (Q.Role == "mechanic") return Pick(Mechanic);
		if (Q.Role == "docker") return Pick(Docker);
		if (Q.Role == "officer") return Pick(Officer);
		return Pick(Soldier);
	}
}

// ---------------------------------------------------------------- start

void UFortLifeStart::Tick(float Dt)
{
	Super::Tick(Dt);
	if (bDone) return;
	static const bool bAlone = FParse::Param(FCommandLine::Get(), TEXT("fortlife")), bNone = FParse::Param(FCommandLine::Get(), TEXT("nofortlife"));
	const UFortLevel* L = UFortLevel::Get(this);
	if (!bAlone && !(L && L->IsReady())) return;
	bDone = true;
	if (!bNone) GetWorld()->SpawnActor<AFortLife>();
}

AFortLife::AFortLife()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

bool AFortLife::ReadPlan(FFortLifeSim& S)
{
	TArray<FString> Lines;
	if (!FFileHelper::LoadFileToStringArray(Lines, *(FPaths::ProjectContentDir() / TEXT("Data/fort_life.txt")))) return false;
	for (const FString& L : Lines)
	{
		TArray<FString> Words;
		L.ParseIntoArrayWS(Words);
		if (Words.Num() < 2) continue;
		const std::string Kind = TCHAR_TO_UTF8(*Words[0]);
		std::vector<std::string> W;
		for (int32 i = 1; i < Words.Num(); ++i) W.push_back(TCHAR_TO_UTF8(*Words[i]));
		if (S.Traffic.Read(Kind, W) || S.Crowd.Read(Kind, W)) continue;
		if (Kind == "guide") S.Guide.Read(W);
		else S.Rest.Add(Words);
	}
	return S.Traffic.Segs.size() > 0 && S.Crowd.People.size() > 0;
}

bool AFortLife::ReadGround(FFlGround& G)
{
	TArray<uint8> B;
	if (!FFileHelper::LoadFileToArray(B, *(FPaths::ProjectContentDir() / TEXT("Data/fort_walk.bin"))) || B.Num() < 24 || FMemory::Memcmp(B.GetData(), "FWK1", 4) != 0) return false;
	int32 H[5];
	FMemory::Memcpy(H, B.GetData() + 4, 20);
	const int64 N = int64(H[2]) * H[3];
	if (N <= 0 || N > 20000000) return false;
	TArray<uint8> Raw;
	Raw.SetNumUninitialized(int32(N * 3));
	if (!FCompression::UncompressMemory(NAME_Zlib, Raw.GetData(), Raw.Num(), B.GetData() + 24, B.Num() - 24)) return false;
	G.X0 = H[0]; G.Y0 = H[1]; G.Nx = H[2]; G.Ny = H[3];
	G.Kind.assign(Raw.GetData(), Raw.GetData() + N);
	G.Height.resize(N);
	FMemory::Memcpy(G.Height.data(), Raw.GetData() + N, N * 2);
	return true;
}

UStaticMeshComponent* AFortLife::AddMesh(const TCHAR* Path, USceneComponent* Under)
{
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!M) { UE_LOG(LogTemp, Warning, TEXT("FortLife: %s is missing"), Path); return nullptr; }
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetupAttachment(Under ? Under : RootComponent.Get());
	C->RegisterComponent();
	Bodies.Add(C);
	return C;
}

int32 AFortLife::FigureOf(const FString& Name)
{
	const int32 Old = Figures.IndexOfByPredicate([&](const UInstancedStaticMeshComponent* C) { return C && C->ComponentHasTag(*Name); });
	if (Old != INDEX_NONE) return Old;
	UInstancedStaticMeshComponent* C = FFortPeople::Make(this, *Name);
	if (!C) return Name == TEXT("soldier_a") ? INDEX_NONE : FigureOf(TEXT("soldier_a"));
	C->ComponentTags.Add(*Name);
	C->SetHasPerInstancePrevTransforms(true);
	return Figures.Add(C);
}

void AFortLife::BeginPlay()
{
	Super::BeginPlay();
	if (FParse::Param(FCommandLine::Get(), TEXT("fortbake"))) { Bake(); return; }
	Sim = MakeShared<FFortLifeSim>();
	if (!ReadPlan(*Sim) || !ReadGround(Sim->Crowd.Ground))
	{
		UE_LOG(LogTemp, Warning, TEXT("FortLife: fort_life.txt or fort_walk.bin cannot be read"));
		Sim.Reset();
		return;
	}
	for (const TArray<FString>& W : Sim->Rest)
	{
		auto F = [&W](int32 i) { return W.IsValidIndex(i) ? FCString::Atod(*W[i]) : 0.0; };
		if (W[0] == TEXT("wheel")) WheelsOf[W[1] == TEXT("car") ? 1 : 0].Add({ FVector(F(3), F(4), F(5)) * 100.0, float(F(2)), float(F(6)), F(7) > 0.5 });
		else if (W[0] == TEXT("still") && W.Num() >= 10)      // figure clip x y m-over-the-ground m-round-him-where-the-ground-is yaw from to
		{
			const int32 Fig = FigureOf(W[1]);
			if (Fig == INDEX_NONE) continue;
			double Low = 1e9;
			for (int32 k = 0; k < 8; ++k) Low = FMath::Min(Low, Sim->Crowd.Ground.HeightAt(F(3) + F(6) * FMath::Cos(k * PI / 4), F(4) + F(6) * FMath::Sin(k * PI / 4)));
			FStill S;
			S.At = FTransform(FRotator(0, F(7), 0), World({ F(3), F(4), Low + F(5) }));
			S.From = float(F(8));
			S.To = float(F(9));
			S.Figure = Fig;
			S.Instance = FFortPeople::Add(Figures[Fig], FTransform(FQuat::Identity, S.At.GetLocation(), FVector(0.001)), FFortPeople::RandomLook(*W[1], 300 + Stills.Num() * 7), HasClip(*W[2]) ? *W[2] : TEXT("table"));
			Stills.Add(S);
		}
		else if (W[0] == TEXT("prop") && W.Num() >= 7)      // mesh x y m-over-the-ground yaw scale
		{
			if (UStaticMeshComponent* M = AddMesh(*FString::Printf(TEXT("/Game/Flight/Fort/Buildings/Props/%s.%s"), *W[1], *W[1])))
			{
				double Low = 1e9;
				for (int32 k = 0; k < 8; ++k) Low = FMath::Min(Low, Sim->Crowd.Ground.HeightAt(F(2) + 1.6 * FMath::Cos(k * PI / 4), F(3) + 1.6 * FMath::Sin(k * PI / 4)));
				M->SetWorldTransform(FTransform(FRotator(0, F(5), 0), World({ F(2), F(3), Low + F(4) }), FVector(F(6))));
				M->SetCollisionProfileName(TEXT("BlockAll"));
				M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				M->SetCullDistance(25000.f);
			}
		}
		else if (W[0] == TEXT("line")) continue;      // HangOut
		else if (W[0] == TEXT("boat")) for (int32 i = 1; i + 1 < W.Num(); i += 2) BoatLine.Add(UFortState::Centre + FVector(F(i), F(i + 1), 0.0) * 100.0);
	}

	const uint32 Seed = 11;
	Sim->Traffic.Start(9, 5, Seed);
	for (const FFlCrowd::FSite& L : Sim->Crowd.Sites) Sim->Traffic.Expose(L.P);
	Sim->Guide.OnGround(Sim->Crowd.Ground);
	Sim->Crowd.AlsoLanes = Sim->Guide.Ways();
	Sim->Crowd.Start(Sim->Traffic, Seed);
	Sim->Crowd.Settle(AFlightDayNight::Hour);
	ShownHour = AFlightDayNight::Hour;

	// ---- vehicles
	const TCHAR* const WheelMesh[2] = { TEXT("SM_FortLorry_Wheel"), TEXT("SM_FortCar_Wheel") };
	for (int32 k = 0; k < 2; ++k)
	{
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *(FString(Folder) + WheelMesh[k]), nullptr, LOAD_NoWarn | LOAD_Quiet);
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCullDistances(int32(BodyCull), int32(BodyCull));
		C->SetHasPerInstancePrevTransforms(true);
		C->SetupAttachment(RootComponent);
		C->RegisterComponent();
		Wheels[k] = C;
	}
	const int32 Num = int32(Sim->Traffic.Vehicles.size());
	int32 Open = 0;
	for (int32 i = 0; i <= Num + 1; ++i)      // the follow-me car, and the lorry that it leads
	{
		if (i == Num && !Sim->Guide.bThere || i > Num && !Sim->Guide.bGuest) break;
		const EFlVehicle Kind = i == Num ? EFlVehicle::Car : i > Num ? Sim->Guide.Guest.Kind : Sim->Traffic.Vehicles[i].Kind;
		const TCHAR* const Names[] = { TEXT("SM_FortLorry_Tarp"), TEXT("SM_FortLorry_Open"), TEXT("SM_FortLorry_Fuel"), TEXT("SM_FortCar_Body") };
		FShownCar S;
		S.bLorry = Kind != EFlVehicle::Car;
		S.Body = AddMesh(*(FString(Folder) + Names[int32(Kind)]));
		if (S.Body)
		{
			S.Body->SetCullDistance(float(BodyCull));
			// something on the open ones; one of them drives empty
			static const TCHAR* const Loads[] = { TEXT("SM_FortLorry_LoadA"), TEXT("SM_FortLorry_LoadB"), TEXT("SM_FortLorry_LoadC"), nullptr };
			if (const TCHAR* L = Kind == EFlVehicle::Open ? Loads[i > Num ? 0 : Open++ % 4] : nullptr)
				if (UStaticMeshComponent* Load = AddMesh(*(FString(Folder) + L), S.Body)) Load->SetCullDistance(float(BodyCull));
			S.Body->SetCollisionProfileName(TEXT("BlockAllDynamic"));
			S.Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		const int32 k = S.bLorry ? 0 : 1;
		S.Wheels = Wheels[k]->GetInstanceCount();
		for (int32 w = 0; w < WheelsOf[k].Num(); ++w) Wheels[k]->AddInstance(FTransform(FQuat::Identity, UFortState::Centre, FVector(0.001)), true);
		// somebody at the wheel
		if (const int32 F = FigureOf(FString(FFortPeople::Soldiers()[i % FFortPeople::Soldiers().Num()])); F != INDEX_NONE)
			S.Driver = F * 1000 + FFortPeople::Add(Figures[F], FTransform(FQuat::Identity, UFortState::Centre, FVector(0.001)), FFortLook(), TEXT("sit"));
		if (i == Num && S.Body)
		{
			UStaticMeshComponent* Board = AddMesh(TEXT("/Engine/BasicShapes/Cube.Cube"), S.Body);
			if (Board)
			{
				Board->SetRelativeLocationAndRotation(FVector(-95.0, 0, 205.0), FRotator::ZeroRotator);
				Board->SetRelativeScale3D(FVector(0.05, 1.3, 0.34));
				if (UMaterialInstanceDynamic* M = Board->CreateDynamicMaterialInstance(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"))))
					M->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.75f, 0.42f, 0.01f));
				Board->SetCullDistance(60000.f);
				for (const float Side : { -1.f, 1.f })
				{
					UTextRenderComponent* T = NewObject<UTextRenderComponent>(this);
					T->SetMobility(EComponentMobility::Movable);
					T->SetText(FText::FromString(TEXT("FOLLOW ME")));
					T->SetTextRenderColor(FColor(12, 12, 12));
					T->SetWorldSize(23.f);
					T->SetHorizontalAlignment(EHTA_Center);
					T->SetVerticalAlignment(EVRTA_TextCenter);
					T->SetupAttachment(S.Body);
					T->SetRelativeLocationAndRotation(FVector(-95.0 + Side * 3.0, 0, 205.0), FRotator(0, Side > 0 ? 0.f : 180.f, 0));
					T->SetCullDistance(20000.f);
					T->RegisterComponent();
				}
			}
		}
		Cars.Add(S);
	}
	Boat = AddMesh(*(FString(Folder) + TEXT("SM_FortBoat_Body")));
	BoatRadar = Boat ? AddMesh(*(FString(Folder) + TEXT("SM_FortBoat_Radar")), Boat) : nullptr;
	if (BoatRadar) BoatRadar->SetRelativeLocation(FVector(-90.0, 0, 605.0));

	// on deck: one at the bow with glasses, one beside the bridge, one aft
	if (const int32 F = Boat ? FigureOf(TEXT("sailor")) : INDEX_NONE; F != INDEX_NONE)
	{
		static const TCHAR* const Does[] = { TEXT("binoculars"), TEXT("stand"), TEXT("pockets") };
		for (int32 i = 0; i < 3; ++i) Crew.Add({ F * 1000 + FFortPeople::Add(Figures[F], FTransform(FQuat::Identity, UFortState::Centre, FVector(0.001)), FFortPeople::RandomLook(TEXT("sailor"), 40 + i), Does[i]), FMoved() });
	}

	// ---- people
	const FTransform Away(FQuat::Identity, UFortState::Centre, FVector(0.001));
	int32 Players = 0;      // counted as the crowd does it, the team follows from it
	for (size_t i = 0; i < Sim->Crowd.People.size(); ++i)
	{
		const FFlPerson& Q = Sim->Crowd.People[i];
		FShownPerson S;
		const FString Name(UTF8_TO_TCHAR(Q.Figure.c_str()));
		S.Figure = FigureOf(Name);
		for (const FFlPerson::FDuty& D : Q.Duties) S.bDrill |= D.Group <= -2 && D.Group != -1000 && Sim->Crowd.Ranks[-2 - D.Group].Clip[0] == 'm';
		FFortLook Look = FFortPeople::RandomLook(*Name, int32(i));
		static const FVector3f Skins[] = { { -1.f, -1.f, -1.f }, { 0.42f, 0.25f, 0.16f }, { 0.20f, 0.105f, 0.060f }, { 0.56f, 0.36f, 0.26f }, { 0.105f, 0.055f, 0.034f } };
		if (S.bDrill)      // the squad in one dress: beret, the same jacket and trousers
		{
			Look = FFortLook();
			Look.Gear = 2;
			Look.Skin = Skins[i % 5];
		}
		for (const FFlPerson::FDuty& D : Q.Duties) if (D.To > 19.f || D.From > D.To || D.From < 5.5f) Look.Gear &= ~128;      // no sunglasses at the camp fire or at night
		if (Q.Role != "patrol") Look.Gear &= ~512;      // nobody eats, plays or works with his pack on
		S.bCap = (Look.Gear & 1) != 0;
		if (S.Figure != INDEX_NONE) S.Instance = FFortPeople::Add(Figures[S.Figure], Away, Look, TEXT("stand"));
		// whoever plays football changes for it
		for (const FFlPerson::FDuty& D : Q.Duties)
			if (D.Group == -1000 && S.Sport < 0)
			{
				static const TCHAR* const Bodies5[] = { TEXT("sport"), TEXT("soldier_b"), TEXT("sport"), TEXT("radar"), TEXT("sport") };      // most of them in shorts
				const int32 Body = Players / 2 % 5;
				if (const int32 F = FigureOf(Bodies5[Body]); F != INDEX_NONE)
				{
					FFortLook L;      // no caps
					L.Skin = Skins[(Players * 3 + Players / 2 + 1) % 5];      // no two of a kind among the five who share a figure
					L.Top = Players % 2 ? FVector3f(0.42f, 0.035f, 0.03f) : FVector3f(0.035f, 0.08f, 0.30f);
					if (Body % 2) L.Low = FVector3f(0.05f, 0.06f, 0.05f);
					S.Sport = F * 1000 + FFortPeople::Add(Figures[F], Away, L, TEXT("stand"));
				}
				++Players;
			}
		Shown.Add(S);
	}
	for (int32 i = 0; i < 24; ++i)
		if (UStaticMeshComponent* M = AddMesh(TEXT("/Game/Flight/Fort/Buildings/Props/crate.crate")))
		{
			M->SetCullDistance(15000.f);
			M->SetVisibility(false);
			Crates.Add(M);
		}
	Ball = AddMesh(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (Ball)
	{
		Ball->SetWorldScale3D(FVector(0.22));
		Ball->SetCullDistance(20000.f);
		if (UMaterialInstanceDynamic* M = Ball->CreateDynamicMaterialInstance(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"))))
			M->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.8f, 0.8f, 0.78f));
	}
	// from the bollard 3.2 m before him through both hands, the end on the ground
	for (int32 g = 0; g < int32(Sim->Crowd.Groups.size()); ++g)
		for (int32 k = 0; k < int32(Sim->Crowd.Groups[g].size()); ++k)
		{
			const FFlSpot& Q = Sim->Crowd.Groups[g][k];
			if (Q.Clip != "rope" || !HasClip(TEXT("rope"))) continue;
			const FTransform At(FRotator(0, FMath::RadiansToDegrees(Q.Yaw), 0), World({ Q.P.X, Q.P.Y, Sim->Crowd.Ground.HeightAt(Q.P.X, Q.P.Y) }));
			const FVector L[] = { FVector(306, 3, 40), FVector(56, 3, 96), FVector(16, 3, 98), FVector(22, 9, 45), FVector(30, 14, 2), FVector(-25, 48, 2) };
			FRope R;
			R.Group = g;
			R.Spot = k;
			for (int32 i = 0; i + 1 < UE_ARRAY_COUNT(L); ++i)
				if (UStaticMeshComponent* C = AddMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")))
				{
					const FVector A = At.TransformPosition(L[i]), B = At.TransformPosition(L[i + 1]);
					C->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(B - A).ToQuat(), (A + B) * 0.5, FVector(0.034, 0.034, (FVector::Dist(A, B) + 2.0) * 0.01)));
					C->SetCullDistance(9000.f);
					if (UMaterialInstanceDynamic* M = C->CreateDynamicMaterialInstance(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"))))
						M->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.30f, 0.22f, 0.12f));
					R.Parts.Add(C);
				}
			Ropes.Add(R);
		}
	FindParts();
	HangOut();
	UE_LOG(LogTemp, Display, TEXT("FortLife: %d vehicles, %d people of %d figures, %d moving parts, ground %s"), Cars.Num(), Shown.Num(), Figures.Num(), Parts.Num(), *FString::Printf(TEXT("%d x %d m"), Sim->Crowd.Ground.Nx, Sim->Crowd.Ground.Ny));
}

void AFortLife::EndPlay(const EEndPlayReason::Type Why)
{
	if (Sim) Sim->WaitAll();
	Super::EndPlay(Why);
}

/** Tagged actors of the level that turn. */
void AFortLife::FindParts()
{
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		for (const FName& Tag : It->Tags)
		{
			TArray<FString> W;
			Tag.ToString().ParseIntoArray(W, TEXT(":"));
			if (W.Num() < 2 || !W[0].StartsWith(TEXT("Fort"))) continue;
			FPart P;
			P.Actor = *It;
			P.Rest = It->GetActorRotation();
			if (W[0] == TEXT("FortRadar")) { P.Kind = 0; P.Rpm = W.IsValidIndex(2) ? FCString::Atof(*W[2]) : 12.f; }
			else if (W[0] == TEXT("FortRotor")) P.Kind = 1;
			else if (W[0] == TEXT("FortCrane")) P.Kind = 2;
			else if (W[0] == TEXT("FortBarrier"))
			{
				P.Kind = 3;
				for (size_t b = 0; b < Sim->Traffic.Barriers.size(); ++b) if (FString(UTF8_TO_TCHAR(Sim->Traffic.Barriers[b].Name.c_str())).EndsWith(W[1])) P.Barrier = int32(b);
				if (P.Barrier < 0) { UE_LOG(LogTemp, Warning, TEXT("FortLife: nobody knows the barrier %s"), *W[1]); continue; }
			}
			else continue;
			if (It->GetRootComponent() && It->GetRootComponent()->Mobility != EComponentMobility::Movable)
			{
				UE_LOG(LogTemp, Warning, TEXT("FortLife: %s cannot turn, it is not movable"), *It->GetName());
				continue;
			}
			Parts.Add(P);
		}
}

double AFortLife::Ground(const FVector& At, double Up, double Down, double Otherwise) const
{
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FortLife), false, this);
	return GetWorld()->LineTraceSingleByObjectType(Hit, At + FVector(0, 0, Up), At - FVector(0, 0, Down), FCollisionObjectQueryParams(ECC_WorldStatic), Params) ? Hit.ImpactPoint.Z : Otherwise;
}

// ---------------------------------------------------------------- every picture

void AFortLife::Hide(bool bHide)
{
	if (bShown == !bHide) return;
	bShown = !bHide;
	SetActorHiddenInGame(bHide);
	if (bHide)
		for (FShownCar& C : Cars)
			if (C.Body && C.bSolid) { C.Body->SetCollisionEnabled(ECollisionEnabled::NoCollision); C.bSolid = false; }
}

void AFortLife::Tick(float Dt)
{
	Super::Tick(Dt);
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Sim || !Cam || Dt <= 0.f) return;
	const FVector Eye = Cam->GetCameraLocation(), Look = Cam->GetCameraRotation().Vector();
	static const bool bCheck = FParse::Param(FCommandLine::Get(), TEXT("fortvisit")), bScenes = FParse::Param(FCommandLine::Get(), TEXT("fortscenes"));
	if (FVector::DistSquared2D(Eye, UFortState::Centre) > FMath::Square(Reach))
	{
		if (bCheck) { Sim->Step.Wait(); Check(Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0)), Dt); }
		if (bScenes) { Sim->Step.Wait(); Scenes(Dt); }
		Hide(true);
		bAway = true;
		return;
	}
	SCOPE_CYCLE_COUNTER(STAT_FortLifeShow);
	const double T0 = FPlatformTime::Seconds();
	Sim->Step.Wait();             // done long ago, unless the picture took no time at all
	const double Waited = FPlatformTime::Seconds() - T0;
	Hide(false);
	++Frame;
	Clock += Dt;

	ACessnaPawn* P = Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	const double C0 = FPlatformTime::Seconds();
	if (bCheck) Check(P, Dt);
	if (bScenes) Scenes(Dt);
	const double Own = FPlatformTime::Seconds() - C0;      // the test script is not part of the game
	Hear();
	Visitors(P, Dt);
	const double T1 = FPlatformTime::Seconds();
	ShowCars(Dt, Eye, Look);
	const double T2 = FPlatformTime::Seconds();
	ShowPeople(Eye, Look);
	const double T3 = FPlatformTime::Seconds();
	ShowBoat(Dt, Eye);
	ShowParts(Dt, Eye);
	ShowCloths(Dt, Eye);
	MoodNow(P, Dt);

	// somebody turned the clock, or we come back after a while
	const float Hour = AFlightDayNight::Hour;
	float Jump = FMath::Abs(Hour - ShownHour);
	Jump = FMath::Min(Jump, 24.f - Jump);
	Sim->bSettle = bAway || Jump > 0.3f;
	bAway = false;
	ShownHour = Hour;
	Sim->Hour = Hour;
	Sim->Dt = FMath::Min(Dt, 0.25f);
	Sim->bCrowd = Sim->Mood == EFlMood::Alarm || FVector::DistSquared2D(Eye, UFortState::Centre) < FMath::Square(250000.0);
	static const FString Posed = []() { FString V; FParse::Value(FCommandLine::Get(), TEXT("-fortpose="), V); return V; }();
	if (!Posed.IsEmpty())
	{
		FString M, T;
		Posed.Split(TEXT(":"), &M, &T);
		if (Sim->bSettle || FVector::DistSquared(Eye, LastEye) > FMath::Square(3000.0)) Pose(FCString::Atoi(*M), FCString::Atof(*T));
		LastEye = Eye;
		return;
	}
	Sim->Launch();

	static const bool bCost = FParse::Param(FCommandLine::Get(), TEXT("fortcost"));
	if (!bCost) return;
	const double Ms = (FPlatformTime::Seconds() - T0 - Own) * 1000.0;
	CostSum += Ms;
	CostVisit += (T1 - T0 - Waited - Own) * 1000.0;
	CostRest += (FPlatformTime::Seconds() - T3) * 1000.0;
	CostCars += (T2 - T1) * 1000.0;
	CostPeople += (T3 - T2) * 1000.0;
	CostMost = FMath::Max(CostMost, Ms);
	if (Waited > 0.0001) UE_LOG(LogTemp, Display, TEXT("FortLife: waited %.2f ms for the other thread"), Waited * 1000.0);
	if (++CostN >= 300)
	{
		UE_LOG(LogTemp, Display, TEXT("FortLife: %.3f ms on the game thread on average, %.3f ms at most, of 300 pictures (vehicles %.3f, people %.3f, visitor and sounds %.3f, boat, parts and start %.3f); the other thread %.3f ms"), CostSum / CostN, CostMost, CostCars / CostN, CostPeople / CostN, CostVisit / CostN, CostRest / CostN, Sim->StepMs);
		CostSum = CostMost = CostCars = CostPeople = CostVisit = CostRest = 0.0;
		CostN = 0;
	}
}

void AFortLife::Hear()
{
	UFortState* St = UFortState::Get(this);
	UFortSound* Snd = UFortSound::Get(this);
	auto Pass = [&](std::vector<FFlEvent>& L)
	{
		for (const FFlEvent& E : L)
		{
			const FVector W = World(E.P) + FVector(0, 0, 150);
			if (FCStringAnsi::Strcmp(E.What, "kick") == 0) { if (Snd) Snd->Play(EFortSfx::Kick, W); }
			else if (St) St->OnSound.Broadcast(FName(UTF8_TO_TCHAR(E.What)), W);
		}
		L.clear();
	};
	Pass(Sim->Traffic.Events);
	Pass(Sim->Crowd.Events);
}

void AFortLife::Say(ACessnaPawn* P, const FString& Text, float Seconds)
{
	P->Notice = Text;
	P->NoticeLeft = Seconds;
	NoticeAge = 0.f;
}

/** Where the player is and what the people make of it. */
void AFortLife::Visitors(ACessnaPawn* P, float Dt)
{
	Sim->Obstacles.clear();
	Sim->bLowPass = false;
	Sim->Traffic.bRunwayFree = true;
	Sim->bTaxi = false;
	SinceLowPass += Dt;
	SinceTower += Dt;
	NoticeAge += Dt;
	Sim->Traffic.Busy = FMath::Lerp(1.f, 0.35f, AFlightDayNight::NightFactor);
	bVisitorDown = false;
	if (!P) return;

	const FVector Ue = P->GetActorLocation();
	const FFlVec At = Local(Ue);
	const FPlayerModel& M = P->Model;
	const float Speed = float(M.VelBody.Size());
	const bool bFeet = M.IsWalker(), bJeep = M.IsJeep(), bPlane = !bFeet && !bJeep && !M.IsModel();
	if (At.Size2D() > 5000.0) { bWasFlying = bPlane; bLanded = false; return; }

	const double High = P->AltitudeAglM;
	bVisitorDown = At.Size2D() < 2200.0 && (bFeet || bJeep || bPlane && (M.bOnGround || High < 1.5));
	Sim->Aircraft = At;
	if (High < 6.f) Sim->Obstacles.push_back({ At, bFeet ? 0.4f : bJeep ? 1.6f : M.bJet || M.IsHeli() ? 7.f : 5.f, bFeet || bJeep });
	if (const FPlayerModel* V = P->ParkedVehicle())
	{
		const FFlVec Vp = { V->PosNed.X - UFortState::Centre.X * 0.01, V->PosNed.Y - UFortState::Centre.Y * 0.01, -V->PosNed.Z };
		Sim->Obstacles.push_back({ Vp, V->IsJeep() ? 1.8f : V->bJet || V->IsHeli() ? 7.f : 5.f, false });
	}

	FRandomStream R(int32(Clock * 1000.f));
	if (bPlane)
	{
		const bool bGround = M.bOnGround || High < 1.5;
		const FFlVec End = Sim->Guide.Stand;
		const bool bField = FFlVec::Dist2D(At, End) < 1400.0;
		const bool bRunway = Sim->Guide.OnRunway(At, 12.0);
		// on it, or on the way to it: within the next minute low over it at this speed and rate of descent
		const FVector V = M.Attitude.RotateVector(M.VelBody);          // north, east, down, m/s
		bool bComing = false;
		if (!bGround && High < 500.0)
			for (float T = 0.f; T <= 60.f && !bComing; T += 3.f)
				bComing = High - V.Z * T < 90.0 && Sim->Guide.OnRunway(FFlVec(At.X + V.X * T, At.Y + V.Y * T), 25.0);
		Sim->Traffic.bRunwayFree = !(bComing || bGround && bRunway);
		if (!bGround && High > 8.0) { bWasFlying = true; bLanded = false; bLeadSaid = false; }
		if (bGround && bWasFlying && bField && Speed < 45.f) { bLanded = true; bWasFlying = false; }
		const bool bStarts = M.ThrottleActual > 0.75f && Speed > 10.f;
		Sim->bTaxi = bLanded && bGround && bField && !bStarts;
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		Sim->Aircraft = At;
		Sim->Heading = FMath::DegreesToRadians(Heading);
		Sim->Speed = Speed;
		if (!bGround && High < 170.0 && Speed > 28.f && At.Size2D() < 1300.0 && SinceLowPass > 5.f && !bComing)
		{
			Sim->bLowPass = true;
			Sim->Pass = At;
			SinceLowPass = 0.f;
			if (Sim->Mood != EFlMood::Alarm && SinceTower > 90.f && NoticeAge > 8.f && High < 90.0)
			{
				static const TCHAR* const Tower[] = {
					TEXT("Tower Tormenta: »Schön! Und jetzt noch einmal, die Köchin hat gerade nicht hingeschaut.«"),
					TEXT("Tower Tormenta: »Die Wäsche war schon fast trocken. Jetzt ist sie auf dem Radar.«"),
					TEXT("Tower Tormenta: »Winken Sie zurück, sonst sind die Leute beleidigt!«"),
					TEXT("Tower Tormenta: »Haltungsnote neun Komma fünf. Landebahn ist frei, Kaffee ist heiß.«") };
				Say(P, Tower[R.RandHelper(UE_ARRAY_COUNT(Tower))], 6.f);
				SinceTower = 0.f;
			}
		}
	}
	else bWasFlying = bLanded = false;

	if (Sim->Guide.bMet)
	{
		Sim->Guide.bMet = false;
		if (!bLeadSaid) Say(P, TEXT("Willkommen auf Isla Tormenta! Roll dem gelben Schild nach, das Auto zeigt dir deinen Platz."), 7.f);
		bLeadSaid = true;
	}
	if (Sim->Guide.bArrived)
	{
		Sim->Guide.bArrived = false;
		Say(P, TEXT("Geparkt! Alle Türen stehen offen. Schau dich ruhig um."), 7.f);
	}
	if (Sim->Crowd.Speaker >= 0)
	{
		const FFlPerson& Q = Sim->Crowd.People[Sim->Crowd.Speaker];
		if (NoticeAge > 7.f && (bFeet || bJeep && Speed < 4.f))
		{
			Say(P, TEXT("»") + Line(Q, AFlightDayNight::Hour, bJeep, R) + TEXT("«"), 6.f);
			if (UFortSound* Snd = UFortSound::Get(this)) Snd->Play(EFortSfx::Mumble, World(Q.P) + FVector(0, 0, 160), 1.f, 0.88f + 0.05f * (Q.Seed % 6));
		}
		Sim->Crowd.Speaker = -1;
	}
}

/** Moves an instance and tells the picture where it was before; false: nothing to do, it stands still. */
bool AFortLife::Put(UInstancedStaticMeshComponent* C, int32 I, const FTransform& T, FMoved& M)
{
	const bool bSame = T.Equals(M.Last, 0.01);
	if (bSame && M.bStill) return false;
	// a jump, or not shown in the last picture: no motion
	const bool bMotion = !bSame && M.At + 1 == Frame && FVector::DistSquared(T.GetLocation(), M.Last.GetLocation()) < FMath::Square(150.0) && T.GetScale3D().Equals(M.Last.GetScale3D(), 0.01);
	static TArray<FTransform> Now, Before;
	Now.SetNum(1);
	Before.SetNum(1);
	Now[0] = T;
	Before[0] = bMotion ? M.Last : T;
	C->BatchUpdateInstancesTransforms(I, Now, Before, true, false, true);
	M.Last = T;
	M.At = Frame;
	M.bStill = !bMotion;
	return true;
}

void AFortLife::ShowPeople(const FVector& Eye, const FVector& Look)
{
	uint32 Dirty = 0;
	const FFlCrowd& C = Sim->Crowd;
	const UFootFight* Foot = UFootFight::Get(this);
	const bool bAnybody = Sim->bCrowd && !(Foot && Foot->IsOn());      // the fight on foot: those who do not fight are indoors
	for (int32 i = 0; i < Shown.Num(); ++i)
	{
		FShownPerson& S = Shown[i];
		const FFlPerson& Q = C.People[i];
		const bool bOut = bAnybody && C.Outside(Q);
		if (S.Instance < 0 || !bOut && !S.bOut) continue;
		FVector W = World({ Q.P.X, Q.P.Y, C.Ground.HeightAt(Q.P.X, Q.P.Y) });
		const FVector D = W - Eye;
		const double Dist = D.Size();
		// far or behind the camera: seldom
		const uint32 Every = Dist > PeopleReach ? 30 : Dist > 2500.0 && (D | Look) < Dist * 0.35 ? 10 : Dist > 15000.0 ? 4 : 1;
		if (bOut == S.bOut && (Frame + i) % Every)
		{
			if (!S.Move.bStill && Put(Figures[S.bSport ? S.Sport / 1000 : S.Figure], S.bSport ? S.Sport % 1000 : S.Instance, S.Move.Last, S.Move)) Dirty |= 1u << (S.bSport ? S.Sport / 1000 : S.Figure);
			continue;
		}
		const bool bSits = Q.State == FFlPerson::Staying && (Q.Clip[0] == 's' && Q.Clip[1] == 'i' && Q.Clip[2] == 't' || Q.Clip[0] == 'e' && Q.Clip[1] == 'a' || Q.Clip[0] == 't' && Q.Clip[1] == 'a' && Q.Clip[2] == 'b' || Q.Clip[0] == 'c' && Q.Clip[1] == 'a' && Q.Clip[3] == 'd');       // on a log or bench, which the scan took for ground: the bare ground beside it counts
		const float Up = Q.State == FFlPerson::Staying && Q.Spot >= 0 && Q.Duty >= 0 ? C.Groups[Q.Duty][Q.Spot].Up * 100.f : 0.f;
		if (bSits || Up > 0.f)
		{
			double Low = 0.0;
			for (int32 k = 0; k < 8; ++k)
				Low = FMath::Min(Low, C.Ground.HeightAt(Q.P.X + 1.3 * FMath::Cos(k * PI / 4), Q.P.Y + 1.3 * FMath::Sin(k * PI / 4)) * 100.0 + UFortState::Centre.Z - W.Z);
			S.LiftTo = float(FMath::Max(Low, -60.0)) + Up;
		}
		else if (Dist < 6000.0 && (Frame / Every + i) % (Dist < 3000.0 ? 3 : 10) == 0) S.LiftTo = float(Ground(W, 60.0, 90.0, W.Z) - W.Z);      // near ones often, or the shadow comes off the feet
		S.Lift = Dist < 6000.0 ? FMath::Lerp(S.Lift, S.LiftTo, Dist < 3000.0 ? 0.6f : 0.3f) : 0.f;
		W.Z += S.Lift;
		const bool bSport = S.Sport >= 0 && Q.State == FFlPerson::Playing;
		const int32 F = bSport ? S.Sport / 1000 : S.Figure, I = bSport ? S.Sport % 1000 : S.Instance;
		const FVector Size(!bOut ? 0.001 : S.bDrill ? 1.0 : 0.96 + 0.02 * (Q.Seed % 5));
		if (S.Sport >= 0 && bSport != S.bSport)        // the other one goes
		{
			const int32 Fo = bSport ? S.Figure : S.Sport / 1000, Io = bSport ? S.Instance : S.Sport % 1000;
			Figures[Fo]->UpdateInstanceTransform(Io, FTransform(FQuat::Identity, W, FVector(0.001)), true, false, true);
			Dirty |= 1u << Fo;
			S.Clip.Reset();
			S.Move = FMoved();
		}
		S.bSport = bSport;
		S.bOut = bOut;
		if (Put(Figures[F], I, FTransform(FRotator(0, FMath::RadiansToDegrees(Q.Yaw), 0), W, Size), S.Move)) Dirty |= 1u << F;
		const TCHAR* Clip = ClipOf(Q, Clock, Sim->Guide.State != FFlGuide::Home);
		if (S.bCap && FCString::Strncmp(Clip, TEXT("tray"), 4) == 0) Clip = TEXT("stand");      // cap and tray are one place in the figure
		const float V = Q.ClipSpeed > 0.05f ? FMath::RoundToFloat(Q.ClipSpeed * 5.f) / 5.f : -1.f;
		if (S.Clip != Clip || !FMath::IsNearlyEqual(V, S.Speed, 0.01f))
		{
			float Phase = -1.f;
			if (S.bDrill && Q.State == FFlPerson::InRank && V > 0.f)      // in step: the same foot for all of them, whenever they began
				if (const FFortClip* K = FFortPeople::Find(Clip); K && K->Metres > 0.f) Phase = FMath::Frac(V / K->Metres * float(GetWorld()->GetTimeSeconds()));
			FFortPeople::Play(Figures[F], I, Clip, V, Phase);
			S.Clip = Clip;
			S.Speed = V;
			Dirty |= 1u << F;
		}
	}
	if (Frame % 15 == 4)
		for (FRope& R : Ropes)
		{
			const FFlSpot& Q = C.Groups[R.Group][R.Spot];
			const FFlPerson* Who = bAnybody && Q.Owner >= 0 ? &C.People[Q.Owner] : nullptr;
			const bool bHeld = Who && Who->State == FFlPerson::Staying && Who->React <= 0.f && FFlVec::Dist2D(Who->P, Q.P) < 0.2;
			if (bHeld == R.bShown) continue;
			R.bShown = bHeld;
			for (UStaticMeshComponent* P : R.Parts) P->SetVisibility(bHeld);
		}
	if (Frame % 30 == 7)      // those who never leave their place cost nothing but this
		for (FStill& S : Stills)
		{
			const float H = Sim->Hour;
			if (FVector::DistSquared(Eye, S.At.GetLocation()) > FMath::Square(9000.0)) S.bGone = C.Mood == EFlMood::Alarm;      // these have no way to run: they are gone when nobody can see them go
			const bool bNow = bAnybody && !S.bGone && (S.From <= S.To ? H >= S.From && H < S.To : H >= S.From || H < S.To);
			if (bNow == S.bShown) continue;
			S.bShown = bNow;
			FTransform T = S.At;
			if (!bNow) T.SetScale3D(FVector(0.001));
			Figures[S.Figure]->UpdateInstanceTransform(S.Instance, T, true, false, true);
			Dirty |= 1u << S.Figure;
		}
	for (int32 f = 0; f < Figures.Num(); ++f) if (Dirty >> f & 1) Figures[f]->MarkRenderInstancesDirty();
	if (Frame % 20 == 1) for (UInstancedStaticMeshComponent* F : Figures) F->UpdateBounds();
	// sparks and arc burn only while the welder stands at his engine
	if (const int32 G = int32(std::find(C.GroupNames.begin(), C.GroupNames.end(), "schweissen") - C.GroupNames.begin()); bAnybody && G < int32(C.GroupNames.size()) && C.Groups[G].size())
		if (const FFlSpot& W = C.Groups[G][0]; W.Owner >= 0)
			if (const FFlPerson& Q = C.People[W.Owner]; Q.State == FFlPerson::Staying && Q.Spot == 0 && Q.Duty == G && FCStringAnsi::Strcmp(Q.Clip, "engine") == 0)
				if (UFortEffects* Fx = UFortEffects::Get(this))
					Fx->Weld(World({ Q.P.X + 0.6 * FMath::Cos(Q.Yaw), Q.P.Y + 0.6 * FMath::Sin(Q.Yaw), C.Ground.HeightAt(Q.P.X, Q.P.Y) + 1.1 }));
	for (int32 i = 0; i < Crates.Num(); ++i)
	{
		const bool bThere = bAnybody && i < int32(C.Dropped.size());
		if (Crates[i]->IsVisible() == bThere) continue;
		if (bThere)
		{
			FFlVec P = C.Dropped[i].first;
			P.Z = C.Ground.HeightAt(P.X, P.Y);
			Crates[i]->SetWorldTransform(FTransform(FRotator(0, FMath::RadiansToDegrees(C.Dropped[i].second), 0), World(P), FVector(1.4)));
		}
		Crates[i]->SetVisibility(bThere);
	}
	if (Ball)
	{
		const bool bBall = bAnybody && C.bBall;
		if (Ball->IsVisible() != bBall) Ball->SetVisibility(bBall);
		if (bBall && FVector::DistSquared(Eye, World(C.Ball)) < FMath::Square(20000.0))
			Ball->SetWorldLocation(World(C.Ball) + FVector(0, 0, 11.0));
	}
}

/** For the visit: how many sit in the air, more than half a metre from the seat of a vehicle that is drawn, or roll without it. */
int32 AFortLife::Loose() const
{
	int32 N = 0;
	auto Away = [](const UInstancedStaticMeshComponent* C, int32 I, const UStaticMeshComponent* Body, double Far)
	{
		FTransform T;
		return C && Body && C->GetInstanceTransform(I, T, true) && T.GetScale3D().X > 0.5 && (!Body->IsVisible() || !Body->GetStaticMesh() || FVector::Dist(T.GetLocation(), Body->GetComponentLocation()) > Far);
	};
	for (const FShownCar& S : Cars)
	{
		if (S.Driver >= 0) N += Away(Figures[S.Driver / 1000], S.Driver % 1000, S.Body, 260.0);
		const int32 k = S.bLorry ? 0 : 1;
		for (int32 w = 0; w < WheelsOf[k].Num(); ++w) N += Away(Wheels[k], S.Wheels + w, S.Body, 330.0);
	}
	for (const TPair<int32, FMoved>& K : Crew) N += Away(Figures[K.Key / 1000], K.Key % 1000, Boat, 1100.0);
	return N;
}

void AFortLife::ShowCars(float Dt, const FVector& Eye, const FVector& Look)
{
	UFortEffects* Fx = UFortEffects::Get(this);
	UFortSound* Snd = UFortSound::Get(this);
	const ACessnaPawn* P = Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	const FVector Me = P ? P->GetActorLocation() : Eye;
	const int32 Num = int32(Sim->Traffic.Vehicles.size());
	bool bDirty[2] = { false, false };
	uint32 Drivers = 0;
	for (int32 i = 0; i < Cars.Num(); ++i)
	{
		FShownCar& S = Cars[i];
		if (!S.Body) continue;
		const bool bGuide = i == Num;
		FFlVec F, R;
		float V, A = 0.f, Steer;
		double Way;
		bool bRuns;
		if (bGuide)
		{
			const FFlGuide& G = Sim->Guide;
			const FFlVec D(FMath::Cos(G.Yaw), FMath::Sin(G.Yaw));
			const FFlGround& Gr = Sim->Crowd.Ground;
			F = G.P + D * 1.2; F.Z = Gr.HeightAt(F.X, F.Y);
			R = G.P - D * 1.2; R.Z = Gr.HeightAt(R.X, R.Y);
			V = G.V; Way = G.Way; Steer = G.SteerDeg; bRuns = G.State != FFlGuide::Home;
		}
		else
		{
			const FFlVehicle& Q = i > Num ? Sim->Guide.Guest : Sim->Traffic.Vehicles[i];
			F = Q.FrontAxle; R = Q.RearAxle; V = Q.V; A = Q.A; Way = Q.Way; Steer = Q.SteerDeg; bRuns = Q.bMoving || Q.Wait < 4.f;
		}
		FVector Fw = World(F), Rw = World(R);
		const FVector Mid = (Fw + Rw) * 0.5, D = Mid - Eye;
		const double Dist = D.Size();
		const uint32 Every = Dist > 120000.0 ? 12 : Dist > 30000.0 ? 4 : Dist > 18000.0 ? 3 : Dist > 3000.0 && (D | Look) < Dist * 0.42 ? 5 : Dist > 5000.0 ? 2 : 1;      // setting a body is what costs most here
		const bool bNow = (Frame + i) % Every == 0;
		const FVector Vel = (Fw - Rw).GetSafeNormal() * V * 100.0;
		// on the ground that is really there
		const uint32 Turn = Frame / Every + i;
		if (Dist < 14000.0 && bNow && Turn % (Dist < 3000.0 ? 3u : 6u) == 0 && (Turn % 60 == 0 || FVector::DistSquared(Mid, S.Felt) > 100.0))      // one that stands needs it only now and then
		{
			S.Felt = Mid;
			const FVector Side = FVector(-(Fw.Y - Rw.Y), Fw.X - Rw.X, 0).GetSafeNormal() * (S.bLorry ? 100.0 : 70.0);
			const double Zl = Ground(Rw - Side, 80, 120, Rw.Z), Zr = Ground(Rw + Side, 80, 120, Rw.Z);
			S.FrontTo = float(Ground(Fw, 80, 120, Fw.Z) - Fw.Z);
			S.RearTo = float((Zl + Zr) * 0.5 - Rw.Z);
			S.RollTo = float(FMath::RadiansToDegrees(FMath::Atan2(Zl - Zr, Side.Size() * 2.0)));
		}
		if (Dist < 14000.0)
		{
			const float K = 1.f - FMath::Exp(-Dt * 9.f);
			S.FrontLift += (S.FrontTo - S.FrontLift) * K;
			S.RearLift += (S.RearTo - S.RearLift) * K;
			S.Roll += (S.RollTo - S.Roll) * K;
		}
		else S.FrontLift = S.RearLift = S.Roll = 0.f;
		Fw.Z += S.FrontLift;
		Rw.Z += S.RearLift;
		S.Nod = FMath::FInterpTo(S.Nod, FMath::Clamp(A * 0.45f, -1.6f, 1.2f), Dt, 5.f);
		S.Rev = FMath::FInterpTo(S.Rev, bRuns ? FMath::Clamp(0.12f + V / 18.f + FMath::Max(A, 0.f) * 0.18f, 0.f, 1.f) : 0.f, Dt, 3.f);
		if (bRuns)
		{
			if (Dist < 60000.0 && Snd) Snd->Engine(i + 1, S.bLorry ? EFortLoop::Lorry : EFortLoop::Car, Mid + FVector(0, 0, 100), Vel, S.Rev);
			// runway and apron are paved
			if (Fx && bNow && Dist < 90000.0 && V > 1.f && !(R.X < -700.0 && R.X > -930.0)) Fx->Dust(i + 1, Rw, Vel, S.bLorry ? 200.f : 140.f);
		}
		// out of reach or parked: whoever sat in it and its wheels go at once. They are instances of their own and would stay in the air where the vehicle was last
		if (S.bDriver && !(Dist < DriverReach && (bRuns || bGuide)))
		{
			Put(Figures[S.Driver / 1000], S.Driver % 1000, FTransform(FQuat::Identity, Mid, FVector(0.001)), S.DriverMove);
			Drivers |= 1u << S.Driver / 1000;
			S.bDriver = false;
		}
		if (S.bWheels && Dist > WheelReach)
		{
			const int32 k = S.bLorry ? 0 : 1;
			for (int32 w = 0; w < WheelsOf[k].Num(); ++w) Put(Wheels[k], S.Wheels + w, FTransform(FQuat::Identity, Mid, FVector(0.001)), S.WheelMove[w]);
			bDirty[k] = true;
			S.bWheels = false;
		}
		if (!bNow) continue;
		FRotator Rot = (Fw - Rw).Rotation();
		Rot.Roll = S.Roll;
		// the origin lies on the ground in the middle of the vehicle
		const FTransform Base(Rot, Rw + (Fw - Rw).GetSafeNormal() * (S.bLorry ? 200.0 : 118.0));
		const FTransform Body = FTransform(FRotator(S.Nod, 0, FMath::Clamp(-Steer * V * V * 0.0016f, -2.5f, 2.5f))) * Base;
		const bool bSolid = FVector::DistSquared(Mid, Me) < FMath::Square(3500.0);      // moving a body that can be run into costs twice as much
		if (bSolid != S.bSolid) { S.Body->SetCollisionEnabled(bSolid ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision); S.bSolid = bSolid; }
		const bool bSame = S.Body->GetComponentTransform().Equals(Body, 0.02);
		if (!bSame) S.Body->SetWorldTransform(Body, false, nullptr, ETeleportType::None);
		// further away the haze is nothing one sees, the headlights are
		if (S.bLorry && bRuns && Fx && Dist >= 15000.0 && Dist < 50000.0) Fx->Headlight(i + 1, Body.TransformPosition(FVector(349, 0, 134)), Body.GetUnitAxis(EAxis::X), 86.f);
		if (S.bLorry && bRuns && Fx && Dist < 15000.0) Fx->Exhaust(i + 1, Body.TransformPosition(FVector(62, 112, 275)), Vel, FMath::Clamp(A * 0.6f, 0.f, 1.f), Body.GetUnitAxis(EAxis::X));
		if (!S.bLorry && bRuns && Fx && Dist < 40000.0) Fx->Headlight(i + 1, Body.TransformPosition(FVector(178, 0, 86)), Body.GetUnitAxis(EAxis::X), 56.f);
		// one that stands still and has settled: nothing to move until it starts or we come nearer or go away
		const int32 Near = (Dist < WheelReach ? 1 : 0) + (Dist < DriverReach ? 2 : 0) + (bRuns ? 4 : 0);
		S.Still = V == 0.f && Near == S.Near && bSame && FMath::Abs(S.Nod) < 0.01f ? S.Still + 1 : 0;
		S.Near = Near;
		const bool bRests = S.Still > 3;
		if (Dist < WheelReach && !bRests)
		{
			S.bWheels = true;
			const int32 k = S.bLorry ? 0 : 1;
			for (int32 w = 0; w < WheelsOf[k].Num(); ++w)
			{
				const FWheel& Wh = WheelsOf[k][w];
				const double Turned = FMath::Fmod(Way / Wh.Radius, 2.0 * PI);
				// the other side is turned round, not mirrored: mirrored instances among others are drawn inside out
				const FQuat Q = FQuat(FVector::UpVector, Wh.bSteer ? FMath::DegreesToRadians(Steer) : 0.0) * FQuat(FVector::RightVector, Turned) * FQuat(FVector::UpVector, Wh.ScaleY < 0.f ? PI : 0.0);
				bDirty[k] |= Put(Wheels[k], S.Wheels + w, FTransform(Q, Wh.At) * Base, S.WheelMove[w]);
			}
		}
		if (S.Driver >= 0 && Dist < DriverReach && !bRests && (bRuns || bGuide))
		{
			S.bDriver = true;
			const FVector Seat = S.bLorry ? FVector(105, -55, 152 - 53) : FVector(-5, -38, 86 - 53);
			if (Put(Figures[S.Driver / 1000], S.Driver % 1000, FTransform(FQuat::Identity, Seat, FVector(0.95)) * Body, S.DriverMove)) Drivers |= 1u << S.Driver / 1000;
		}
	}
	for (int32 k = 0; k < 2; ++k) if (bDirty[k]) { Wheels[k]->MarkRenderInstancesDirty(); if (Frame % 60 == 2) Wheels[k]->UpdateBounds(); }
	for (int32 f = 0; f < Figures.Num(); ++f) if (Drivers >> f & 1) Figures[f]->MarkRenderInstancesDirty();
}

void AFortLife::ShowBoat(float Dt, const FVector& Eye)
{
	const int32 N = BoatLine.Num();
	if (!Boat || N < 8) return;
	// slow in the bay, faster outside
	const int32 K = int32(BoatAt) % N;
	const float Speed = BoatLine[K].Y > UFortState::Centre.Y - 60000.0 ? 3.2f : 8.5f;
	const double Step = FMath::Max(FVector::Dist2D(BoatLine[K], BoatLine[(K + 1) % N]), 50.0);
	BoatAt = FMath::Fmod(BoatAt + Speed * 100.0 * Dt / Step, double(N));
	const double Dist = FVector::Dist(BoatLine[K], Eye);
	if (Dist > 200000.0 && Frame % 5) return;
	auto At = [this, N](double S)
	{
		const int32 i = int32(FMath::Floor(S));
		const double F = S - i;
		const auto P = [&](int32 k) { return BoatLine[((k % N) + N) % N]; };
		return P(i) * (1.0 - F) + P(i + 1) * F;
	};
	FVector C = At(BoatAt);
	const FVector Dir = (At(BoatAt + 1.6) - At(BoatAt - 1.6)).GetSafeNormal2D(), Turn = (At(BoatAt + 5.0) - At(BoatAt + 3.0)).GetSafeNormal2D();
	const float Lean = float(FVector::CrossProduct(Dir, Turn).Z) * Speed * 1.6f;
	C.Z = 6.0 * FMath::Sin(Clock * 1.1f);
	const FRotator Rot(0.6f * FMath::Sin(Clock * 0.9f) + (Speed > 5.f ? 2.2f : 0.3f), Dir.Rotation().Yaw, 1.6f * FMath::Sin(Clock * 0.7f) - Lean);
	Boat->SetWorldLocationAndRotation(C, Rot);
	const bool bCrew = Dist < 70000.0;
	if (!bCrew && bCrewThere)      // not left behind over the water
	{
		for (TPair<int32, FMoved>& M : Crew) Put(Figures[M.Key / 1000], M.Key % 1000, FTransform(FQuat::Identity, C, FVector(0.001)), M.Value);
		if (Crew.Num()) Figures[Crew[0].Key / 1000]->MarkRenderInstancesDirty();
	}
	bCrewThere = bCrew;
	if (bCrew)
	{
		static const FTransform Deck[] = { FTransform(FRotator(0, 0, 0), FVector(490, 25, 164)), FTransform(FRotator(0, 25, 0), FVector(150, 192, 133)), FTransform(FRotator(0, 200, 0), FVector(-690, -80, 117)) };
		bool bNew = false;
		for (int32 i = 0; i < Crew.Num(); ++i) bNew |= Put(Figures[Crew[i].Key / 1000], Crew[i].Key % 1000, Deck[i] * Boat->GetComponentTransform(), Crew[i].Value);
		if (bNew) Figures[Crew[0].Key / 1000]->MarkRenderInstancesDirty();
	}
	if (BoatRadar && Dist < 60000.0) BoatRadar->SetRelativeRotation(FRotator(0, FMath::Fmod(Clock * 144.f, 360.f), 0));
	const FVector Vel = Dir * Speed * 100.0;
	if (UFortEffects* Fx = UFortEffects::Get(this)) Fx->Wake(BoatKey, C + Dir * 930.0, Vel, 1900.f, 470.f);
	if (UFortSound* Snd = Dist < 90000.0 ? UFortSound::Get(this) : nullptr) Snd->Engine(BoatKey, EFortLoop::Boat, C, Vel, Speed > 5.f ? 0.7f : 0.25f);
}

void AFortLife::ShowParts(float Dt, const FVector& Eye)
{
	for (FPart& P : Parts)
	{
		AActor* A = P.Actor.Get();
		if (!A) continue;
		const double Dist = FVector::Dist(A->GetActorLocation(), Eye);
		if (P.Kind == 3)
		{
			const float Want = 80.f * FMath::SmoothStep(0.f, 1.f, Sim->Traffic.Barriers[P.Barrier].Open);
			if (FMath::IsNearlyEqual(Want, P.Angle, 0.05f)) continue;
			P.Angle = Want;
			A->SetActorRotation(P.Rest + FRotator(Want, 0, 0));
			continue;
		}
		if (Dist > 150000.0) continue;
		if (P.Kind == 0) P.Angle += P.Rpm * 6.f * Dt;
		else if (P.Kind == 1)
		{
			// now and then the crew lets it turn for a minute
			const float T = FMath::Fmod(Clock + 200.f, 300.f);
			const float V = FMath::Min(FMath::SmoothStep(0.f, 20.f, T), 1.f - FMath::SmoothStep(80.f, 110.f, T));
			if (V <= 0.f) continue;
			P.Angle += V * 900.f * Dt;
		}
		else
		{
			// ship, a pause, lorry, a pause
			if (Sim->Mood != EFlMood::Alarm) CraneClock += Dt;
			const float T = FMath::Fmod(CraneClock, 80.f);
			const float Want = 85.f * (FMath::SmoothStep(5.f, 25.f, T) - FMath::SmoothStep(45.f, 65.f, T));
			if (FMath::IsNearlyEqual(Want, P.Angle, 0.01f)) continue;
			P.Angle = Want;
		}
		P.Angle = FMath::Fmod(P.Angle, 360.f);
		if (Dist > 40000.0 && (Frame + uint32(&P - Parts.GetData())) % 3) continue;      // far away every third picture is enough
		A->SetActorRotation(P.Rest.Quaternion() * FQuat(FVector::UpVector, FMath::DegreesToRadians(P.Angle)));
	}
}

// ---------------------------------------------------------------- alarm, giving up

static TAutoConsoleVariable<int32> CVarLifeMood(TEXT("fort.LifeMood"), -1, TEXT("Garrison of Isla Tormenta: -1 as the fight says, 0 routine, 1 alarm, 2 given up"));

int32 AFortLife::MoodOf(bool bHostile, EFortAlert Alert, bool bDown)
{
	if (!bHostile || Alert == EFortAlert::Calm) return 0;
	return Alert == EFortAlert::Disarmed ? 2 : bDown ? 0 : 1;      // whoever has made it to the ground is a guest
}

void AFortLife::MoodNow(ACessnaPawn* P, float Dt)
{
	UFortState* St = UFortState::Get(this);
	const int32 Forced = MoodForced >= 0 ? MoodForced : CVarLifeMood.GetValueOnGameThread();
	int32 Want = 0;
	if (Forced >= 0) Want = FMath::Min(Forced, 2);
	else if (St) Want = MoodOf(St->bHostile, St->Alert, bVisitorDown);
	// the plane may turn round at the edge of the danger zone: not in and out of the houses every few seconds
	CalmFor = Want == 0 ? CalmFor + Dt : 0.f;
	if (MoodShown == 1 && Want == 0 && Forced < 0 && !bVisitorDown && CalmFor < 8.f) Want = 1;

	const int32 N = int32(Sim->Crowd.Sites.size());
	Sim->Sites.assign(N, {});
	if (St)
		for (const FFortSite& S : St->Sites)
			if (S.Id >= 1 && S.Id <= N) { Sim->Sites[S.Id - 1].bAlive = S.bAlive; Sim->Sites[S.Id - 1].bUnderFire = S.bUnderFire; }
	for (int32 i = 0; i < N; ++i) Sim->Sites[i].bUnderFire |= (FakeFire >> i & 1) != 0;

	MoodFor += Dt;
	if (Want != MoodShown)
	{
		const FVector Tower = World({ -838, 575, 30 });
		if (Want == 1) ++Sirens;
		if (St && Want == 1) St->OnSound.Broadcast(TEXT("siren_on"), Tower);
		if (St && MoodShown == 1) St->OnSound.Broadcast(TEXT("siren_off"), Tower);
		Sim->bParty = Want == 2 && MoodShown >= 0;      // not when the game begins like that
		if (Sim->bParty) SayIn = 7.f;
		MoodShown = Want;
		MoodFor = 0.f;
		Sim->Mood = EFlMood(Want);
	}
	if (SayIn > 0.f && (SayIn -= Dt) <= 0.f && P && MoodShown == 2)
	{
		static const TCHAR* const L[] = {
			TEXT("Tower Tormenta: »Schon gut, schon gut! Wir hängen die Bettlaken raus. Landebahn ist frei, Kaffee ist heiß.«"),
			TEXT("Tower Tormenta: »Sie haben gewonnen. Die Unterhose an der Leine gehört dem General, bitte nicht lachen.«"),
			TEXT("Tower Tormenta: »Wir geben auf! Kommen Sie runter, es gibt Fischeintopf. Das ist keine Drohung.«") };
		Say(P, L[FMath::RandHelper(UE_ARRAY_COUNT(L))], 8.f);
	}
}

/** -fortpose: everybody as he is some seconds after the change, then nothing moves on. */
void AFortLife::Pose(int32 M, float Seconds)
{
	auto Play = [this](float S)
	{
		for (int32 i = 0; i < int32(S / 0.05f); ++i)
		{
			Sim->Dt = 0.05f;
			Sim->Launch();
			Sim->Step.Wait();
			Sim->Search.Wait();
			Sim->bSettle = false;
		}
	};
	Sim->Aircraft = Local(UGameplayStatics::GetPlayerCameraManager(this, 0)->GetCameraLocation());
	Sim->Sites.assign(Sim->Crowd.Sites.size(), {});
	Sim->Mood = EFlMood::Routine;
	Sim->bParty = true;
	Sim->bCrowd = Sim->bSettle = true;
	Play(20.f);
	if (M != 1) { Sim->Mood = EFlMood::Alarm; Play(45.f); }
	Sim->Mood = EFlMood(FMath::Clamp(M, 0, 2));
	for (auto& L : Sim->Sites) L.bAlive = M != 2;      // they give up when all are gone
	MoodShown = MoodForced = M;
	MoodFor = Seconds;
	Play(Seconds);
	Sim->Traffic.Events.clear();
	Sim->Crowd.Events.clear();
	int32 Out = 0, Runs = 0;
	for (const FFlPerson& Q : Sim->Crowd.People) { Out += Q.State != FFlPerson::Inside; Runs += Q.V > 2.3f; }
	UE_LOG(LogTemp, Display, TEXT("FortLife: posed mood %d after %.0f s: %d people outside, %d of them run"), M, Seconds, Out, Runs);
}

/** The washing lines of the plan (line x y yaw metres what...): posts and rope always, sheets and long johns only after giving up. */
void AFortLife::HangOut()
{
	UMaterialInterface* Plain = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	auto Paint = [this, Plain](UPrimitiveComponent* C, int32 Slot, const FLinearColor& Colour)
	{
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Plain, this);
		M->SetVectorParameterValue(TEXT("Color"), Colour);
		C->SetMaterial(Slot, M);
	};
	// a piece of cloth from the rope down, both sides; X along the rope, soft folds that get deeper towards the hem
	auto Piece = [](TArray<FVector>& V, TArray<int32>& T, TArray<FVector>& Nrm, float X0, float X1, float Z0, float Z1, float X2, float X3, int32 Nx, float Seed)
	{
		auto At = [&](float U, float W)
		{
			const float X = FMath::Lerp(FMath::Lerp(X0, X1, U), FMath::Lerp(X2, X3, U), W), Z = FMath::Lerp(Z0, Z1, W);
			const float Deep = FMath::Clamp(-Z / 160.f, 0.f, 1.f);
			const float Folds = 2.6f * FMath::Sin(X * 0.21f + Z * 0.006f + Seed) + 1.8f * FMath::Sin(X * 0.33f - Z * 0.011f + Seed * 2.3f);
			const float Y = Folds * (0.45f + Deep) + 10.f * Deep * FMath::Sin(X * 0.03f + Z * 0.012f + Seed * 2.f);
			return FVector(X, Y, Z - 2.5f * (1.f - FMath::Cos(X * 0.13f)) * (1.f - Deep * 0.6f) - 5.f * Deep * FMath::Sin(X * 0.045f + Seed));      // sags between the pegs, the hem is uneven
		};
		constexpr int32 Nz = 8;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const int32 First = V.Num();
			for (int32 j = 0; j <= Nz; ++j)
				for (int32 i = 0; i <= Nx; ++i)
				{
					const float U = float(i) / Nx, W = float(j) / Nz;
					const FVector N = FVector::CrossProduct(At(U + 0.02f, W) - At(U - 0.02f, W), At(U, W + 0.02f) - At(U, W - 0.02f)).GetSafeNormal() * (Side ? -1.0 : 1.0);
					V.Add(At(U, W) + N * 0.25);
					Nrm.Add(N);
				}
			for (int32 j = 0; j < Nz; ++j)
				for (int32 i = 0; i < Nx; ++i)
				{
					const int32 A = First + j * (Nx + 1) + i, B = A + 1, C = A + Nx + 1, D = C + 1;
					if (Side) T.Append({ A, B, C, B, D, C });
					else T.Append({ A, C, B, B, C, D });
				}
		}
	};
	for (const TArray<FString>& W : Sim->Rest)
	{
		if (W[0] != TEXT("line") || W.Num() < 6) continue;
		const FFlVec A{ FCString::Atod(*W[1]), FCString::Atod(*W[2]) };
		const double Yaw = FMath::DegreesToRadians(FCString::Atod(*W[3])), Long = FCString::Atod(*W[4]);
		const FFlVec D(FMath::Cos(Yaw), FMath::Sin(Yaw)), B = A + D * Long;
		auto Up = [this](const FFlVec& P, double Z) { return World({ P.X, P.Y, Sim->Crowd.Ground.HeightAt(P.X, P.Y) + Z }); };
		const FVector Ta = Up(A, 2.35), Tb = Up(B, 2.35);
		auto Rod = [&](const FVector& P, const FVector& Q, double Thick, const FLinearColor& Colour)
		{
			UStaticMeshComponent* C = AddMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
			if (!C) return;
			C->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Q - P).ToQuat(), (P + Q) * 0.5, FVector(Thick, Thick, FVector::Dist(P, Q) * 0.01)));
			C->SetCullDistance(Thick > 0.05 ? 20000.f : 6000.f);
			Paint(C, 0, Colour);
		};
		Rod(Up(A, -0.3), Ta + FVector(0, 0, 8), 0.09, FLinearColor(0.16f, 0.10f, 0.06f));
		Rod(Up(B, -0.3), Tb + FVector(0, 0, 8), 0.09, FLinearColor(0.16f, 0.10f, 0.06f));
		Rod(Ta, Tb, 0.012, FLinearColor(0.35f, 0.30f, 0.22f));
		const int32 Num = W.Num() - 5;
		for (int32 i = 0; i < Num; ++i)
		{
			UProceduralMeshComponent* C = NewObject<UProceduralMeshComponent>(this);
			C->SetMobility(EComponentMobility::Movable);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetupAttachment(RootComponent);
			C->RegisterComponent();
			const float Seed = float(Cloths.Num()) * 1.7f;
			auto Section = [&](int32 k, TArray<FVector>& V, TArray<int32>& T, TArray<FVector>& N, const FLinearColor& Colour)
			{
				C->CreateMeshSection_LinearColor(k, V, T, N, {}, {}, {}, false);
				Paint(C, k, Colour);
			};
			const FLinearColor White(0.90f, 0.88f, 0.82f);
			if (W[5 + i] == TEXT("johns"))      // waist, two legs; red and white rings
			{
				TArray<FVector> V[2], N[2];
				TArray<int32> T[2];
				for (int32 r = 0; r < 14; ++r)
				{
					const float Z0 = -r * 10.f, Z1 = Z0 - 10.f;
					const int32 k = r % 2;
					if (r < 4) { const float X0 = 34.f + r * 1.5f, X1 = X0 + 1.5f; Piece(V[k], T[k], N[k], -X0, X0, Z0, Z1, -X1, X1, 10, Seed); continue; }
					const float In = 3.f + (r - 4) * 0.9f, Ot = 40.f - (r - 4) * 1.2f;
					for (const float S : { -1.f, 1.f })
					{
						const float L0 = S > 0 ? In : -Ot, R0 = S > 0 ? Ot : -In, L1 = S > 0 ? In + 0.9f : -Ot + 1.2f, R1 = S > 0 ? Ot - 1.2f : -In - 0.9f;
						Piece(V[k], T[k], N[k], L0, R0, Z0, Z1, L1, R1, 5, Seed);
					}
				}
				Section(0, V[0], T[0], N[0], FLinearColor(0.55f, 0.02f, 0.02f));
				Section(1, V[1], T[1], N[1], White);
			}
			else
			{
				TArray<FVector> V, N;
				TArray<int32> T;
				const float Half = FMath::Min(95.f, float(Long * 100.0 / Num * 0.5 - 14.0));
				Piece(V, T, N, -Half, Half, 0.f, -172.f, -Half, Half, 44, Seed);
				Section(0, V, T, N, White);
			}
			FCloth K;
			K.Mesh = C;
			K.Rest = FRotationMatrix::MakeFromX(Tb - Ta).Rotator();
			K.Phase = Seed;
			C->SetWorldLocationAndRotation(FMath::Lerp(Ta, Tb, (i + 0.5) / Num), K.Rest);
			C->SetCullDistance(45000.f);
			C->SetVisibility(false);
			Cloths.Add(K);
		}
	}
}

void AFortLife::ShowCloths(float Dt, const FVector& Eye)
{
	const bool bWant = MoodShown == 2;
	for (int32 i = 0; i < Cloths.Num(); ++i)
	{
		FCloth& C = Cloths[i];
		// one after the other, once somebody can have got there
		const float Want = bWant && MoodFor > 5.f + i * 0.9f ? 1.f : 0.f;
		if (C.Out == Want && (Want == 0.f || FVector::DistSquared(C.Mesh->GetComponentLocation(), Eye) > FMath::Square(25000.0))) continue;
		C.Out = MoodForced >= 0 && MoodFor > 60.f ? Want : FMath::FInterpConstantTo(C.Out, Want, Dt, 1.2f);
		C.Mesh->SetVisibility(C.Out > 0.f);
		if (C.Out <= 0.f) continue;
		const float Swing = 7.f * FMath::Sin(Clock * 1.7f + C.Phase) + 4.f * FMath::Sin(Clock * 2.9f + C.Phase * 2.3f) + 5.f;
		C.Mesh->SetWorldTransform(FTransform(C.Rest.Quaternion() * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Swing)), C.Mesh->GetComponentLocation(), FVector(1.0, 1.0, FMath::Max(C.Out, 0.05f))));
	}
}

// ---------------------------------------------------------------- -fortbake

void AFortLife::Bake()
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* W = GetWorld();
	const FVector C = UFortState::Centre;
	const int32 X0 = -1140, Y0 = -1100, Nx = 2230, Ny = 2230;      // with the six launchers
	const FCollisionObjectQueryParams Static(ECC_WorldStatic);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FortBake), false);
	TArray<uint8> Raw;
	Raw.SetNumZeroed(Nx * Ny * 3);
	int16* High = reinterpret_cast<int16*>(Raw.GetData() + Nx * Ny);
	const FCollisionShape Body = FCollisionShape::MakeBox(FVector(50.0, 50.0, 65.0));      // the whole cell, or a fence would slip through between two
	TMap<FString, int32> In;
	int32 Free = 0, Built = 0;
	for (int32 i = 0; i < Nx; ++i)
		for (int32 j = 0; j < Ny; ++j)
		{
			const FVector At = C + FVector(X0 + i + 0.5, Y0 + j + 0.5, 0) * 100.0;
			FHitResult Top;
			if (!W->LineTraceSingleByObjectType(Top, At + FVector(0, 0, 60000), At - FVector(0, 0, 6000), Static, Params)) continue;
			double Land = Top.ImpactPoint.Z;
			bool bLand = Cast<ALandscapeProxy>(Top.GetActor()) != nullptr;
			FHitResult Under = Top;
			FCollisionQueryParams Q = Params;
			for (int32 n = 0; n < 12 && !bLand; ++n)
			{
				if (Under.GetComponent()) Q.AddIgnoredComponent(Under.GetComponent());      // otherwise the ray starts inside a slab and stays there
				if (!W->LineTraceSingleByObjectType(Under, Under.ImpactPoint - FVector(0, 0, 2), At - FVector(0, 0, 6000), Static, Q)) break;
				Land = Under.ImpactPoint.Z;
				bLand = Cast<ALandscapeProxy>(Under.GetActor()) != nullptr;
			}
			const double Z = Top.ImpactPoint.Z, Over = bLand ? Z - Land : 1000.0;
			High[i * Ny + j] = int16(FMath::Clamp(Over < 60.0 || !bLand ? Z : Land, -30000.0, 32000.0));
			const bool bPier = Land < 50.0 && Z > 60.0 && Z < 400.0;
			if (Over > 30.0) ++Built;
			if (bLand && Over > 215.0 && !bPier)
			{
				// under a roof: eaves, a porch, an open door, a carport. People go there, but do not take it as a short cut
				FHitResult Floor;
				const FVector Head(At.X, At.Y, Land + 185.0);
				if (Land < 40.0 || !W->LineTraceSingleByObjectType(Floor, Head, Head - FVector(0, 0, 230), Static, Params) || Floor.bStartPenetrating) continue;
				const double F = Floor.ImpactPoint.Z;
				if (F - Land > 60.0 || FMath::Abs(Floor.ImpactNormal.Z) < 0.8 || W->OverlapAnyTestByObjectType(FVector(At.X, At.Y, F + 40.0 + 65.0), FQuat::Identity, Static, Body, Params)) continue;
				High[i * Ny + j] = int16(FMath::Clamp(F, -30000.0, 32000.0));
				Raw[i * Ny + j] = 2;
				++Free;
				continue;
			}
			if (Z < 40.0 || FMath::Abs(Top.ImpactNormal.Z) < 0.8 || (Over > 60.0 && !bPier)) continue;
			if (bPier) High[i * Ny + j] = int16(Z);
			if (W->OverlapAnyTestByObjectType(FVector(At.X, At.Y, Z + 40.0 + 65.0), FQuat::Identity, Static, Body, Params))
			{
				TArray<FOverlapResult> Over2;
				if ((i + j) % 7 == 0 && W->OverlapMultiByObjectType(Over2, FVector(At.X, At.Y, Z + 40.0 + 65.0), FQuat::Identity, Static, Body, Params) && Over2.Num() && Over2[0].GetActor())
					++In.FindOrAdd(Over2[0].GetActor()->GetActorNameOrLabel() + TEXT(" ") + GetNameSafe(Over2[0].GetComponent()) + (Top.GetActor() == Over2[0].GetActor() ? TEXT(" stands on it") : TEXT("")));
				continue;
			}
			Raw[i * Ny + j] = 1;
			++Free;
		}
	In.ValueSort(TGreater<int32>());
	int32 Told = 0;
	for (const auto& [Name, Num] : In) if (Told++ < 25) UE_LOG(LogTemp, Display, TEXT("FortLife: in the way: %s, about %d m2"), *Name, Num * 7);
	TArray<uint8> Out;
	int32 Size = FCompression::CompressMemoryBound(NAME_Zlib, Raw.Num());
	Out.SetNumUninitialized(24 + Size);
	const int32 H[5] = { X0, Y0, Nx, Ny, 1 };
	FMemory::Memcpy(Out.GetData(), "FWK1", 4);
	FMemory::Memcpy(Out.GetData() + 4, H, 20);
	bool bOk = FCompression::CompressMemory(NAME_Zlib, Out.GetData() + 24, Size, Raw.GetData(), Raw.Num(), COMPRESS_BiasSize);
	Out.SetNum(24 + Size);
	bOk &= FFileHelper::SaveArrayToFile(Out, *(FPaths::ProjectContentDir() / TEXT("Data/fort_walk.bin")));
	// the tags, local metres, for make_fort_life.py
	FString J;
	TMap<FString, TArray<FString>> By;
	for (TActorIterator<AActor> It(W); It; ++It)
		for (const FName& Tag : It->Tags)
		{
			TArray<FString> P;
			Tag.ToString().ParseIntoArray(P, TEXT(":"));
			if (P.Num() < 2 || !P[0].StartsWith(TEXT("Fort"))) continue;
			const FVector L = (It->GetActorLocation() - C) * 0.01;
			By.FindOrAdd(P[0]).Add(FString::Printf(TEXT("{\"name\": \"%s\", \"x\": %.2f, \"y\": %.2f, \"z\": %.2f, \"yaw\": %.1f}"), *P[1], L.X, L.Y, L.Z, It->GetActorRotation().Yaw));
		}
	for (const auto& [K, L] : By) J += (J.IsEmpty() ? TEXT("{\n") : TEXT(",\n")) + FString::Printf(TEXT("\"%s\": [\n  %s\n]"), *K, *FString::Join(L, TEXT(",\n  ")));
	bOk &= FFileHelper::SaveStringToFile(J.IsEmpty() ? FString(TEXT("{}")) : J + TEXT("\n}\n"), *(FPaths::ProjectDir() / TEXT("Tools/out/fort_tags.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	UE_LOG(LogTemp, Display, TEXT("FortLife: bake %s, %d cells to walk on, %d built over, %.1f MB, %.0f s"), bOk ? TEXT("ok") : TEXT("FAILED"), Free, Built, Out.Num() / 1048576.0, FPlatformTime::Seconds() - T0);
	FPlatformMisc::RequestExit(false);
}
