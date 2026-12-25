#pragma once

#include "CoreMinimal.h"

/** Live state of one DirectInput game controller (wheel, joystick, pedals, gamepad). */
struct FJoyDeviceState
{
	FString Name;
	/** 8 axes in DirectInput order X, Y, Z, Rx, Ry, Rz, Slider0, Slider1; -1..1. */
	static constexpr int32 NumAxes = 8;
	static constexpr int32 NumButtons = 128;
	float Axes[NumAxes] = {};
	bool bAxisPresent[NumAxes] = {};
	bool Buttons[NumButtons] = {};
	/** POV hat 0 in degrees (0 = up, 90 = right), -1 = centred. */
	int32 Pov = -1;
	bool bConnected = false;
	/** Seconds since the device delivers real values (0 right after it was connected: DirectInput then reports 0 everywhere). */
	float LiveTime = 0.f;

	static const TCHAR* AxisName(int32 Index);
};

/**
 * Polls every attached DirectInput game controller. Unreal itself only reads XInput
 * gamepads, so steering wheels like the Thrustmaster T150 need this.
 * Windows only; on other platforms Devices stays empty.
 */
class SPEEDSEATFLIGHT_API FDirectInputDevices
{
public:
	FDirectInputDevices();
	~FDirectInputDevices();

	/** Call once per frame (game thread). Re-enumerates devices every few seconds. */
	void Poll(float DeltaSeconds);

	/** Drops every device and looks for them again. */
	void Reconnect();

	const TArray<FJoyDeviceState>& GetDevices() const { return Devices; }

private:
	struct FImpl;
	TUniquePtr<FImpl> Impl;
	TArray<FJoyDeviceState> Devices;
	float EnumerateTimer = 0.f;
	int32 LastRawDeviceCount = -1;
	void Enumerate();
};
