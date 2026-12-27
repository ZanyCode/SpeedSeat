#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "FlightHUD.generated.h"

class ACessnaPawn;
class UTexture2D;
enum class ECraft : uint8;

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
	/** The menu closed: next time it opens on the main page. */
	void MenuClosed();
	/** The key legend in a test picture: 0 = off, 1 = the short one of the first seconds, 2 = all keys. */
	void SetLegend(int32 How) { bLegendPinned = How == 2; HintTimer = How == 1 ? 0.f : 15.f; }
	/** Pictures of the vehicles for the menu are taken without anything drawn on them. */
	void FocusOn(FName Id) { Focus = Id; }      // -menushots
	bool bNothing = false;

private:
	enum class EPage : uint8 { Main, Graphics, Controls, Sound, Start, Choose, Advanced };
	EPage Page = EPage::Main;
	EPage Home = EPage::Main;        // where "Zurück" and Esc lead: the start page before the first flight, else the main page
	FString EggMsgShown;
	float EggMsgTimer = 0.f;
	float Scale = 1.f;
	float FullW = 1920.f, FullH = 1080.f;      // the screen in the units all positions are given in
	float HintTimer = 0.f;
	float FpsSmoothed = 60.f;
	bool bLegendPinned = false;      // key legend switched on by hand (F1); a short one also shows by itself for the first 15 s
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
	/** Message at the top in the middle; several are stacked. */
	void Toast(const FString& S, const FLinearColor& C, float Alpha = 1.f);
	float ToastY = 84.f;
	/** A key as a small cap; returns its width. */
	float KeyCap(const FString& S, float X, float Yc, float Px, float Alpha = 1.f);
	void DrawCraftIcon(ECraft Craft, float Cx, float Cy, float Size, const FLinearColor& C);
	bool Hovered(float X, float Y, float W, float H) const;
	void Panel(float X, float Y, float W, float H, float Alpha = 0.45f);

	// ---- instruments ----
	struct FReading { const TCHAR* Name; FString Value; const TCHAR* Unit; FLinearColor Color; };
	/** One panel of the instruments, the same for every vehicle: a large number with a bar under it, up to three lines beside it. */
	void Cluster(bool bRight, const FString& Number, const TCHAR* Unit, float Part, float RedFrom, bool bHot, const TArray<FReading>& Lines);
	/** The second panel above it, only with "Ausführlich". */
	void MoreReadings(bool bRight, const TArray<FReading>& Lines, const FString& Foot);
	/** Small lit sign with its right end at Right; returns where the next one ends. */
	float Chip(const FString& S, float Right, float Yc, const FLinearColor& C);
	void DrawCompass(float Heading);
	void DrawInstruments(ACessnaPawn* P);
	/** Eurofighter: symbols on the head-up display glass (flight path, horizon, speed, height, g). */
	void DrawJetHud(ACessnaPawn* P);
	void ToggleLegend();
	void DrawLegend(ACessnaPawn* P, float Alpha, bool bAll);
	void DrawDamageNote(ACessnaPawn* P);
	/** Where the other players are, and who came or left. */
	void DrawPlayers(ACessnaPawn* P);
	void DrawNetNote(ACessnaPawn* P);
	void DrawCalibrationNote(ACessnaPawn* P);

	// ---- menu ----
	void DrawMenu(ACessnaPawn* P);
	void DrawBackdrop(ACessnaPawn* P);
	void DrawStartPage(ACessnaPawn* P);
	void DrawMainPage(ACessnaPawn* P);
	void DrawChoosePage(ACessnaPawn* P);
	void DrawGraphicsPage(ACessnaPawn* P);
	void DrawControlsPage(ACessnaPawn* P);
	void DrawSoundPage(ACessnaPawn* P);
	void DrawAdvancedPage(ACessnaPawn* P);
	/** What is shown on the right of the choice: the vehicle the focus is on. */
	ECraft LookedAt(ACessnaPawn* P) const;
	void Title(const FString& S, const FString& Sub);
	/** Small heading with a line; returns the Y below it. */
	float Section(const TCHAR* S, float Y);
	void Button(const FString& Label, FName Id, float X, float Y, float W, float H = 48.f, bool bActive = false);
	/** Wide button with a second line. */
	void BigButton(const FString& Label, const FString& Sub, FName Id, float Y, float H);
	/** Plus, minus: drawn, not written, so they are large enough. */
	void SignButton(bool bPlus, FName Id, float X, float Y, float Size);
	/** A line of settings with its name on the left; returns the Y of the next one. */
	float RowName(const FString& Name, const FString& Sub, float Y, float H, float W = 300.f);
	float Toggle(const FString& Name, const FString& Sub, FName Id, bool bOn, float Y);
	/** Name, bar, value and the two buttons. ClickId: the bar can be clicked too, in steps of a tenth of it. */
	float Stepper(const FString& Name, const FString& Sub, FName Down, FName Up, const FString& Value, float Part, float Y, const TCHAR* ClickId = nullptr);
	float Segments(const TArray<FString>& Names, const TCHAR* IdPrefix, int32 Chosen, float X, float Y, float W, float H = 44.f);
	/** Clickable place, reachable with the keys too unless bMouseOnly. */
	void Hit(FName Id, float X, float Y, float W, float H, bool bMouseOnly = false);
	/** One clickable binding: the text shrinks to fit, lights up while used; "+ zuweisen" if empty. */
	void BindingCell(const FString& Label, FName Id, float X, float Y, float W, float H, bool bListening, bool bUsed, bool bDouble);
};
