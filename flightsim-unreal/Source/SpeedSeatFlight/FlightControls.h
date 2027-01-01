#pragma once

#include "CoreMinimal.h"
#include "DirectInputDevices.h"
#include "FlightModel.h"

/**
 * Configurable flight controls: keyboard + any DirectInput device (wheel, joystick, pedals).
 *
 * Bindings live in <Saved>/controls.ini (written with documented defaults on first start;
 * delete it to get the defaults back). Format, same idea as the Godot version:
 *
 *   [axis_<anything>]   target = roll|pitch|yaw|throttle|brake, device = "T150|Thrustmaster+150",
 *                       axis = 0..7 (X Y Z Rx Ry Rz Slider0 Slider1), invert, range = full|auto,
 *                       deadzone, expo, sensitivity
 *   [buttons_<anything>] device = ..., <action> = button numbers ("0, 5") or pov_up/down/left/right
 *   [keys]               <action> = UE key names ("W, Up")
 *
 * Several devices can be used at once: per logical axis, the source that was moved last wins.
 */
class SPEEDSEATFLIGHT_API FFlightControlsInput
{
public:
	/** Logical axes, final values. */
	float Pitch = 0.f;     // -1..1, + nose up
	float Roll = 0.f;      // -1..1, + roll right
	float Yaw = 0.f;       // -1..1, + yaw right
	float Throttle = 0.f;  // 0..1
	float Brake = 0.f;     // 0..1
	float BrakeLeft = 0.f, BrakeRight = 0.f;   // toe brakes 0..1
	float TrimRate = 0.f;  // -1/0/+1
	/** Henry 29.11.: on the ground the wheel steers nose wheel + rudder (default on); in the air the wheel does not
	 *  move the rudder (default off), the rudder then comes only from the rudder buttons / axis. */
	bool bWheelSteersGround = true;
	bool bWheelRudderAir = false;
	/** Writes key = value into [general] of controls.ini and reloads. */
	void SetGeneralOption(const FString& Key, const FString& Value);
	float StickyElevator = 0.f;
	/** Jet: the elevator buttons ask for g, so they spring back to neutral instead of staying where you leave them. */
	bool bSpringElevator = false;
	/** Jeep: the paddles change the direction, the throttle keys are a pedal and the pedal is not held. */
	bool bDriving = false;
	/** Apache: the throttle springs back like a pedal, without it the height is held. */
	bool bHover = false;
	void SetKeyThrottle(float T) { KeyThrottle = T; }
	bool bAutoRudder = false;

	/** One-shot actions this frame. */
	TSet<FName> Pressed;
	bool IsHeld(FName Action) const { return Held.Contains(Action); }
	bool WasPressed(FName Action) const { return Pressed.Contains(Action); }

	void Load();
	void Update(float Dt, const TFunctionRef<bool(const FKey&)>& IsKeyDown);
	const TArray<FJoyDeviceState>& GetDevices() const { return Devices.GetDevices(); }

	FString ConfigPath() const;
	/** Tests: another file instead of <Saved>/controls.ini. */
	FString ConfigFile;

	// ---- what is bound right now (Esc -> Steuerung, key legend) ----
	/** Keys of an action as Henry finds them on the keyboard ("Shift links / Num +"), empty = none. */
	FString KeyText(FName Action) const;
	const TArray<FKey> KeysOf(FName Action) const;
	/** Buttons / axis of the wheel or joystick, empty = none. Without a device: the bindings that will be used once it is plugged in. */
	FString ButtonText(FName Action) const;
	FString AxisText(FName Target) const;
	bool IsButtonHeld(FName Action) const;
	enum class ECapture : uint8 { Axis, Button, Key };
	/** One key, button or axis that does several things at once. */
	struct FDouble
	{
		ECapture Kind;
		FString Name;            // "Knopf 4"
		TArray<FName> Actions;
	};
	/** Everything that is bound twice on the keyboard or on the shown wheel (only reported, never changed). */
	TArray<FDouble> DoubleBindings() const;
	/** Raw position -1..1 of the bound axis; false if no such device is connected. */
	bool AxisPosition(FName Target, float& Out) const;
	/** Names of the connected wheels / joysticks (no 3D mice). */
	TArray<FString> WheelNames() const;
	bool IsLatchThrottle() const { return ThrottleMode == TEXT("latch"); }
	/** German name of an action or axis for the menu. */
	static FString ActionLabel(FName Action);

	// ---- binding wizard (Esc -> Steuerung) ----
	/** Start listening for an axis movement, a button of the wheel / joystick or a key. */
	void BeginCapture(FName Target, ECapture Kind);
	/** Binds the key to the action (replaces its keys) and takes it away from any other action. */
	void AssignKey(FName Action, const FKey& Key);
	/** Same for a button of a device; Value = "3" or "pov_up". */
	void AssignButton(FName Action, const FString& Device, const FString& Value);
	void CancelCapture() { bCapturing = false; }
	bool IsCapturing() const { return bCapturing; }
	bool IsCapturing(FName Target, ECapture Kind) const { return bCapturing && CaptureTargetName == Target && CaptureKind == Kind; }
	ECapture CaptureWhat() const { return CaptureKind; }
	FName CaptureTarget() const { return CaptureTargetName; }
	static constexpr float CaptureTimeout = 10.f;      // s
	float CaptureSecondsLeft() const { return FMath::Max(CaptureTimeout - CaptureTime, 0.f); }
	/** Text describing the last finished capture (for the menu). */
	FString LastCaptureText;
	bool bLastCaptureOk = false;
	void ResetToDefaults();
	/** Find the wheel again and learn the rest position of the pedals again (menu button, key "wheel_reset"). */
	void RecalibrateWheel() { bReconnect = true; }
	/** Seconds left to keep the feet off the pedals; then down to -3 while the result is shown; -3 = nothing to show. */
	float CalibrationTime = -3.f;
	/** After a reset: keyboard throttle and the sticky elevator go back to neutral (like Godot). */
	void ResetForRespawn();

	static const TArray<FName>& AxisTargets();
	static const TArray<FName>& ButtonActions();

private:
	struct FAxisBinding
	{
		FName Target;
		FString DeviceSpec;
		int32 Axis = 0;
		bool bInvert = false;
		bool bAutoRange = false;
		FPedalRange Range;
		float Deadzone = 0.02f;
		float Expo = 0.f;
		float Sensitivity = 1.f;
		float LastValue = TNumericLimits<float>::Max();
		float RefValue = 0.f;
	};
	struct FButtonBinding
	{
		FName Action;
		FString DeviceSpec;
		int32 Button = -1;      // >= 0: button index
		int32 PovDir = -1;      // 0 up, 1 right, 2 down, 3 left
	};
	struct FKeyBinding
	{
		FName Action;
		FKey Key;
	};

	FDirectInputDevices Devices;
	TArray<FAxisBinding> AxisBindings;
	TArray<FButtonBinding> ButtonBindings;
	TArray<FKeyBinding> KeyBindings;
	TSet<FName> Held;
	TSet<FName> HeldLast;
	TMap<FName, int32> ActiveSource; // logical axis -> binding index, -1 = keyboard

	FString AutoRudderMode = TEXT("auto");
	FString ThrottleMode = TEXT("direct");   // direct | latch (pedal: hold throttle, FThrottleLatch)
	FThrottleLatch ThrottleLatch;
	float KeyAxisRate = 2.5f, KeyAxisReturn = 3.5f, KeyThrottleRate = 0.4f;
	float StickyRate = 0.15f, StickyAccel = 0.6f, StickyMaxRate = 1.f;
	float StickyHold = 0.f;
	float KeyPitch = 0.f, KeyRoll = 0.f, KeyYaw = 0.f, KeyThrottle = 0.f;
	float YawButtonsRamp = 0.f;
	bool bReconnect = false;
	float LearnDelay = 0.5f;

	bool bCapturing = false;
	bool bCaptureEnded = false;
	ECapture CaptureKind = ECapture::Axis;
	FName CaptureTargetName;
	TArray<TArray<float>> CaptureRest;
	float CaptureTime = 0.f;

	static bool SpecMatches(const FString& Spec, const FString& Name);
	static FString DefaultConfigText();
	void Parse(const FString& Text);
	void UpdateCapture(float Dt, const TFunctionRef<bool(const FKey&)>& IsKeyDown);
	void EndCapture(const FString& Text, bool bOk);
	static bool IsBindingDown(const FButtonBinding& B, const FJoyDeviceState& D);
	/** Devices whose bindings are shown: the connected ones, else the one bound in the menu before, else the T150. */
	TArray<FString> ShownDevices() const;
	static FString BindingValue(const FButtonBinding& B);
	/** Replaces the line of an action in [keys]. */
	void WriteKeys(const TMap<FName, TArray<FKey>>& Changes);
	void AppendWizardLines(const FString& Section, const TArray<FString>& Lines);
	float ShapeAxis(FAxisBinding& B, const FJoyDeviceState& D);
};
