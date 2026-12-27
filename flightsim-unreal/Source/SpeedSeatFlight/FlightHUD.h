#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "FlightHUD.generated.h"

class ACessnaPawn;
enum class ECraft : uint8;

/** Flight instruments overlay + the Esc menu (Grafik, Steuerung with live device view and binding). */
UCLASS()
class SPEEDSEATFLIGHT_API AFlightHUD : public AHUD
{
	GENERATED_BODY()
public:
	AFlightHUD();
	virtual void DrawHUD() override;
	virtual void NotifyHitBoxClick(FName BoxName) override;
	/** Main menu at game start: how to fly (runway, in the air, sightseeing flight) and the settings. */
	void ShowStartPage() { Page = Home = EPage::Start; }
	/** First start: what to fly or drive; choosing starts right away. */
	void ShowChoosePage() { Page = EPage::Choose; Home = EPage::Start; }
	/** Esc in the open menu: from any page to its first page; false = already there, the menu closes. */
	bool MenuBack();
	/** What keyboard and wheel stand on, and whether the choice of vehicles is open (menu check). */
	FName MenuFocus() const { return Focus; }
	bool IsChoosing() const { return Page == EPage::Choose; }
	/** The menu closed: next time it opens on the main page. */
	void MenuClosed() { Page = Home = EPage::Main; }

private:
	enum class EPage : uint8 { Main, Graphics, Controls, Sound, Start, Choose };
	EPage Page = EPage::Main;
	EPage Home = EPage::Main;        // where "Zurück" and Esc lead: the start page before the first flight, else the main page
	FString EggMsgShown;
	float EggMsgTimer = 0.f;
	float Scale = 1.f;
	float HintTimer = 0.f;
	float FpsSmoothed = 60.f;
	bool bLegendPinned = false;      // key legend switched on by hand (F1); it also shows by itself for the first 15 s
	double ResetAskedAt = -100.0;    // "Standard wiederherstellen" wants a second click

	// Menu without a mouse: arrows / Enter, number keys, steering wheel, hat and buttons walk through the drawn buttons.
	struct FMenuItem { FName Id; FVector2D Pos, Size; };
	TArray<FMenuItem> Items;         // in drawing order, refilled every frame
	FName Focus;
	EPage FocusPage = EPage::Main;
	bool bNavReady = false;          // false = what is held now does not count until it is released
	TSet<FName> NavHeld;
	float NavRepeat = 0.f;
	void NavigateMenu(ACessnaPawn* P);
	void DrawChoosePage(ACessnaPawn* P, float X, float Y);

	ACessnaPawn* Plane() const;
	// Positions and sizes are in 1080ths of the screen height, HudText and FCanvasPen work in real pixels (times Scale).
	/** Yc = middle of the capitals; returns the width. */
	float Label(const FString& S, float X, float Yc, float Px, const FLinearColor& C, bool bBold = false, float Align = 0.f, float Shadow = 0.f, float Spacing = 0.f);
	/** Message at the top in the middle; several are stacked. */
	void Toast(const FString& S, const FLinearColor& C, float Alpha = 1.f);
	float ToastY = 84.f;
	/** Small lit sign with its right end at Right; returns where the next one ends. */
	float Chip(const FString& S, float Right, float Yc, const FLinearColor& C);
	float ChipX = 0.f;
	/** Small name with a big value under it. */
	void Stat(const TCHAR* Name, const FString& Value, float X, float Y, const FLinearColor& C = FLinearColor::White, const TCHAR* Unit = nullptr);
	/** Round dial with the number in the middle; red from RedFrom on, bHot = red anyway. */
	void Gauge(float Cx, float Cy, float Value, float Max, const FString& Number, const TCHAR* Unit, float RedFrom, bool bHot = false);
	void DrawCompass(float Heading);
	void DrawCraftIcon(ECraft Craft, float Cx, float Cy, float Size, const FLinearColor& C);
	bool Hovered(float X, float Y, float W, float H) const;
	void Text(const FString& S, float X, float Y, const FLinearColor& C = FLinearColor::White, float Size = 1.f, bool bShadow = true);
	void Panel(float X, float Y, float W, float H, float Alpha = 0.45f);
	void Button(const FString& Label, FName Id, float X, float Y, float W, float H = 34.f, bool bActive = false);
	void DrawInstruments(ACessnaPawn* P);
	void DrawJeepPanels(ACessnaPawn* P);
	void DrawWalkPanel(ACessnaPawn* P);
	/** Eurofighter: symbols on the head-up display glass (flight path, horizon, speed, height, g). */
	void DrawJetHud(ACessnaPawn* P);
	void CraftTitle(ACessnaPawn* P, float X, float Y);
	void DrawMenu(ACessnaPawn* P);
	void DrawControlsPage(ACessnaPawn* P, float X, float Y);
	/** One clickable binding: the text shrinks to fit, lights up while used; "+ zuweisen" if empty. */
	void BindingCell(const FString& Label, FName Id, float X, float Y, float W, bool bListening, bool bUsed, bool bDouble);
	/** Text that shrinks to the given width. */
	void FitText(const FString& S, float X, float Y, float W, const FLinearColor& C, float Size);
	void ToggleLegend();
	void DrawLegend(ACessnaPawn* P, float Alpha);
	void DrawDamageNote(ACessnaPawn* P);
	/** Where the other players are, and who came or left. */
	void DrawPlayers(ACessnaPawn* P);
	void DrawNetNote(ACessnaPawn* P);
	void DrawCalibrationNote(ACessnaPawn* P);
};
