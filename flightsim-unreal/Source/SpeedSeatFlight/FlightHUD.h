#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "FlightMap.h"
#include "FlightHUD.generated.h"

class ACessnaPawn;
class UTexture2D;
enum class ECraft : uint8;
enum class EFortAlert : uint8;

/** Instruments (FlightHUD.cpp) and the menu (FlightMenu.cpp), drawn on the canvas. */
UCLASS()
class SPEEDSEATFLIGHT_API AFlightHUD : public AHUD
{
	GENERATED_BODY()
public:
	AFlightHUD();
	virtual void BeginPlay() override;
	virtual void DrawHUD() override;
	virtual void NotifyHitBoxClick(FName BoxName) override;
	/** Main menu at game start: how to fly (runway, in the air, sightseeing flight) and the settings. */
	void ShowStartPage() { Page = Home = EPage::Start; }
	/** First start: what to fly or drive; choosing starts right away. */
	void ShowChoosePage() { Page = EPage::Choose; Home = EPage::Start; }
	/** Keeps the loading picture on the screen until the island runs smoothly, then fades it out. */
	void ShowCurtain();
	/** Esc in the open menu: from any page to its first page; false = already there, the menu closes. */
	bool MenuBack();
	/** What keyboard and wheel stand on, and whether the choice of vehicles is open (menu check). */
	FName MenuFocus() const { return Focus; }
	bool IsChoosing() const { return Page == EPage::Choose; }
	/** The list of missions with this one chosen (CampaignHud.cpp). */
	void ShowCampaignPage(int32 Mission) { Page = EPage::Campaign; CampPick = Mission; }
	/** The menu closed: next time it opens on the main page. */
	void MenuClosed();
	/** The line with the most important keys at the bottom: shown again for its first seconds, or gone. */
	void ShowHints(bool bOn) { HintTimer = bOn ? 0.f : HintTime; }
	/** Pictures of the vehicles for the menu are taken without anything drawn on them. */
	void FocusOn(FName Id) { Focus = Id; }      // -menushots
	bool bNothing = false;
	/** -menushots: the greeting of Isla Tormenta, and how the small map is turned for a picture. */
	void ResetFight() { Fight = FFight(); }      // -menushots: the next picture has its own story
	void ShowFortHint(bool bOn) { FortHint = bOn ? FortHintTime : 0.f; bFortSeen = true; }
	void SetMiniMap(int32 Mode) { MiniMap = Mode; MapRange = 0.f; }

private:
	enum class EPage : uint8 { Main, Graphics, Controls, Sound, Start, Choose, Advanced, Keys, Map, Campaign };
	EPage Page = EPage::Main;
	EPage Home = EPage::Main;        // where "Zurück" and Esc lead: the start page before the first flight, else the main page
	FString EggMsgShown;
	float EggMsgTimer = 0.f;
	float Scale = 1.f;
	float FullW = 1920.f, FullH = 1080.f;      // the screen in the units all positions are given in
	float HintTimer = 0.f;
	float FpsSmoothed = 60.f;
	static constexpr float HintTime = 12.f;      // s
	bool bKeysOnly = false;          // the page with all keys was opened with F1 while playing: Esc and F1 lead back into the game
	int32 MiniMap = 1;               // small map: 0 = north up, 1 = heading up, 2 = off (settings.ini [hud] map)
	float MapRange = 0.f;            // m from its middle to its edge, follows speed and height
	int32 MapPart = 0;               // large map: 0 = both islands, 1 = volcano island, 2 = Isla Tormenta
	static constexpr float FortHintTime = 11.f;      // s
	bool bFortSeen = false;          // the greeting was shown (settings.ini [hud] tormenta_seen)
	float FortHint = 0.f;
	/** Standing after a drive or flight: how long already (s). Then the notice how to get out is shown for a while. */
	float StoodFor = 0.f;
	bool bCameHere = false;
	bool bModal = false;             // a question lies over the page, nothing under it lights up
	bool bAllInstruments = false;    // "Ausführlich": more numbers, seat, frame rate (settings.ini [hud] all)
	double ResetAskedAt = -100.0;    // "Standard wiederherstellen" wants a second click
	int32 ControlsDevice = -1;       // controls page: 0 = keyboard, 1 = wheel, -1 = not chosen yet
	int32 ControlsGroup = 0;

	// the loading picture over the first frames
	bool bCurtain = false;
	int32 CurtainCalm = 0;
	float CurtainTime = 0.f, CurtainFade = 1.f;
	void DrawCurtain();

	// Menu without a mouse: arrows / Enter, number keys, steering wheel, hat and buttons walk through the drawn buttons.
	struct FMenuItem { FName Id; FVector2D Pos, Size; };
	TArray<FMenuItem> Items;         // in drawing order, refilled every frame
	FName Focus;
	EPage FocusPage = EPage::Main;
	bool bNavReady = false;          // false = what is held now does not count until it is released
	TSet<FName> NavHeld;
	float NavRepeat = 0.f;
	FVector2D MouseLast = FVector2D(-1, -1);
	void NavigateMenu(ACessnaPawn* P);

	// pictures from Content/Data/menu, loaded in the background when the menu first needs them
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UTexture2D>> Pictures;
	TSet<FString> PicturesAsked;
	UTexture2D* Picture(const FString& Name, bool bNow = false);
	/** Fills the box, cut to its shape; Focus = which part stays (0..1). */
	void DrawPicture(UTexture2D* T, float X, float Y, float W, float H, float Alpha = 1.f, float FocusX = 0.5f);

	ACessnaPawn* Plane() const;
	// Positions and sizes are in 1080ths of the screen height, HudText and FCanvasPen work in real pixels (times Scale).
	/** Yc = middle of the capitals; returns the width. */
	float Label(const FString& S, float X, float Yc, float Px, const FLinearColor& C, bool bBold = false, float Align = 0.f, float Shadow = 0.f, float Spacing = 0.f);
	/** Text that shrinks to the given width; Yc and Align as above. */
	void Fit(const FString& S, float X, float Yc, float W, float Px, const FLinearColor& C, bool bBold = false, float Align = 0.f);
	/** Several lines, broken at the spaces; returns the Y of the next line. */
	float Wrap(const FString& S, float X, float Yc, float W, float Px, const FLinearColor& C, float LineH);
	float TextWidth(const FString& S, float Px, bool bBold = false) const;
	/** Message at the top in the middle; two at most, stacked. */
	void Toast(const FString& S, const FLinearColor& C, float Alpha = 1.f);
	float ToastY = 84.f;
	int32 ToastCount = 0;
	/** A key as a small cap; returns its width. */
	float KeyCap(const FString& S, float X, float Yc, float Px, float Alpha = 1.f);
	void DrawCraftIcon(ECraft Craft, float Cx, float Cy, float Size, const FLinearColor& C);
	bool Hovered(float X, float Y, float W, float H) const;
	void Panel(float X, float Y, float W, float H, float Alpha = 0.45f);

	// ---- instruments ----
	struct FReading { const TCHAR* Name; FString Value; const TCHAR* Unit; FLinearColor Color; };
	/** One panel of the instruments, the same for every vehicle: a large number with a bar under it, up to three lines beside
	 *  it. RedTo, RedFrom: the red zones at the lower and the upper end of the bar, in parts of it. */
	void Cluster(bool bRight, const FString& Number, const TCHAR* Unit, float Part, float RedTo, float RedFrom, const TArray<FReading>& Lines);
	/** The second panel above it, only with "Ausführlich". */
	void MoreReadings(bool bRight, const TArray<FReading>& Lines, const FString& Foot);
	/** Small sign with a lamp in the colour, red all over for a warning, with its right end at Right; returns where the next one ends. */
	float Chip(const FString& S, float Right, float Yc, const FLinearColor& C);
	void DrawCompass(float Heading);
	void DrawInstruments(ACessnaPawn* P);
	/** Eurofighter: symbols on the head-up display glass (flight path, horizon, speed, height, g). */
	void DrawJetHud(ACessnaPawn* P);
	/** The most important keys in one line at the bottom in the middle. */
	void DrawHints(ACessnaPawn* P, float Alpha);
	void OpenKeysPage(ACessnaPawn* P, bool bFromGame);
	void DrawDamageNote(ACessnaPawn* P);
	/** Where the other players are, and who came or left. */
	void DrawPlayers(ACessnaPawn* P);
	void DrawNetNote(ACessnaPawn* P);

	// ---- map (FlightMap.cpp) ----
	void LoadMapOptions();
	void SaveMapOptions() const;
	void AddMapSymbols(FCanvasPen& Pen, const FFlightMap::FView& V, ACessnaPawn* P, float S);
	/** In the upper right corner: where one is, what lies around, the way to the airfield and to Isla Tormenta. */
	void DrawMiniMap(ACessnaPawn* P);
	/** Over the whole screen, a page of the menu: the game stands still meanwhile. */
	void DrawMapPage(ACessnaPawn* P);
	void OpenMapPage(ACessnaPawn* P, bool bFromGame);
	/** Once, when the second island comes near: what it is. */
	void DrawFortHint(ACessnaPawn* P);
	void DrawCalibrationNote(ACessnaPawn* P);

	// ---- the arcade fight of Isla Tormenta (FortHud.cpp; it only reads UFortState) ----
	/** What the displays remember from one frame to the next. */
	struct FFight
	{
		int32 Level = 0;                         // step that is shown: 0 nothing, 1 seen, 2 a launcher aims, 3 a rocket comes
		float Hold = 0.f, TimeToGo = 99.f;
		bool bRocket = false, bZone = false, bArms = false, bTarget = false, bGoal = false, bKnown = false;
		FVector From = FVector::ZeroVector;      // where the danger is, cm
		int32 Sector = 0, SiteId = 0, Rockets = 0;
		FString Site, OffName;
		int32 Hits = 0;
		float MendAll = 0.f;                     // s the whole repair takes, for the bar
		float Hit = 0.f, Dodged = 0.f, SiteOff = 0.f, Won = 0.f, Mended = 0.f;      // s these messages stay
		uint32 Alive = 0;
		EFortAlert Alert = EFortAlert(0);
		int32 Load[4] = { 0, 0, 0, 0 };
		float Refill[4] = { 0.f, 0.f, 0.f, 0.f };
	} Fight;
	static constexpr float WonTime = 10.f;       // s
	TArray<FBox2D> Taken;                        // where text stands already in this frame
	void UpdateFight(ACessnaPawn* P);
	void DrawFightWarning(ACessnaPawn* P);
	void DrawFightMarks(ACessnaPawn* P);
	/** The fight on foot (FootHud.cpp). True while it is on. */
	bool DrawFoot(ACessnaPawn* P);
	bool OnScreen(const FVector& World, FVector2D& Out) const;

	// ---- the campaign (CampaignHud.cpp) ----
	int32 CampPick = -1;                         // mission chosen on its page, -1 = the next one
	void DrawCampaign(ACessnaPawn* P);
	void DrawCampaignPage(ACessnaPawn* P);
	void DrawCans(float X, float Yc, float Size, uint8 Cans);
	bool ClickCampaign(ACessnaPawn* P, const FString& Id);
	void AddCampaignSymbol(FCanvasPen& Pen, const FFlightMap::FView& V, float S) const;

	void Take(float X, float Y, float W, float H);
	bool Place(const FVector2D& O, float Off, const FVector2D& Size, FVector2D& Out, bool bAbove);
	int32 LastPlace = 0;
	FBox2D GlassBox = FBox2D(ForceInit);         // head-up display of the jet on the screen
	/** Key or button of an action, short; empty = none. */
	FString ActionKey(ACessnaPawn* P, FName Action) const;
	/** Danger zone, launchers and rockets on a map. */
	void AddFightSymbols(FCanvasPen& Pen, const FFlightMap::FView& V, float S, bool bZoneFill);

	// ---- menu ----
	void DrawMenu(ACessnaPawn* P);
	void DrawBackdrop(ACessnaPawn* P);
	void DrawStartPage(ACessnaPawn* P);
	void DrawMainPage(ACessnaPawn* P);
	float DrawTimeOfDay(float Y, bool bSpeed);
	void DrawChoosePage(ACessnaPawn* P);
	void DrawGraphicsPage(ACessnaPawn* P);
	void DrawControlsPage(ACessnaPawn* P);
	void DrawSoundPage(ACessnaPawn* P);
	void DrawAdvancedPage(ACessnaPawn* P);
	/** All keys of this vehicle, over the whole screen. */
	void DrawKeysPage(ACessnaPawn* P);
	/** "Press the new key now", over the dimmed page. */
	void DrawCapturePrompt(ACessnaPawn* P);
	/** What is shown on the right of the choice: the vehicle the focus is on. */
	ECraft LookedAt(ACessnaPawn* P) const;
	void Title(const FString& S, const FString& Sub);
	/** Small heading with a line; returns the Y below it. */
	float Section(const TCHAR* S, float Y);
	/** Main: solid orange, at most one on a page. Chosen: one of several is in force. Danger: asks again before something is lost. */
	enum class ELook : uint8 { Plain, Chosen, Main, Danger };
	void Button(const FString& Label, FName Id, float X, float Y, float W, float H = 48.f, ELook Look = ELook::Plain);
	/** Wide button with a second line. */
	void BigButton(const FString& Label, const FString& Sub, FName Id, float Y, float H, bool bMain = false);
	/** Plus, minus: drawn, not written, so they are large enough. */
	void SignButton(bool bPlus, FName Id, float X, float Y, float Size);
	/** A line of settings with its name on the left; returns the Y of the next one. */
	float RowName(const FString& Name, const FString& Sub, float Y, float H, float W = 300.f);
	float Toggle(const FString& Name, const FString& Sub, FName Id, bool bOn, float Y);
	/** Name, bar, value and the two buttons. ClickId: the bar can be clicked too, in steps of a tenth of it. */
	float Stepper(const FString& Name, const FString& Sub, FName Down, FName Up, const FString& Value, float Part, float Y, const TCHAR* ClickId = nullptr, float H = 0.f);
	float Segments(const TArray<FString>& Names, const TCHAR* IdPrefix, int32 Chosen, float X, float Y, float W, float H = 44.f);
	/** Quiet tabs inside a page: only text, the chosen one underlined. */
	float SubTabs(const TArray<FString>& Names, const TArray<FName>& Ids, int32 Chosen, float Y);
	/** Clickable place, reachable with the keys too unless bMouseOnly. */
	void Hit(FName Id, float X, float Y, float W, float H, bool bMouseOnly = false);
	/** One clickable binding: the text shrinks to fit, lights up while used; "+ zuweisen" if empty. */
	void BindingCell(const FString& Label, FName Id, float X, float Y, float W, float H, bool bListening, bool bUsed, bool bDouble);
};
