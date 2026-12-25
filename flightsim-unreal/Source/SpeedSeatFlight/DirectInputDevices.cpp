#include "DirectInputDevices.h"

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#define DIRECTINPUT_VERSION 0x0800
#include <dinput.h>
#include "Windows/HideWindowsPlatformTypes.h"
#endif

const TCHAR* FJoyDeviceState::AxisName(int32 Index)
{
	static const TCHAR* Names[NumAxes] = { TEXT("X"), TEXT("Y"), TEXT("Z"), TEXT("Rx"), TEXT("Ry"), TEXT("Rz"), TEXT("Slider0"), TEXT("Slider1") };
	return (Index >= 0 && Index < NumAxes) ? Names[Index] : TEXT("?");
}

#if PLATFORM_WINDOWS

struct FDirectInputDevices::FImpl
{
	IDirectInput8W* DI = nullptr;
	struct FDev
	{
		IDirectInputDevice8W* Device = nullptr;
		GUID Instance;
		FString Name;
		bool bAxisPresent[FJoyDeviceState::NumAxes] = {};
		float LiveTime = 0.f;
		bool bLive = false;
	};
	TArray<FDev> Devs;

	~FImpl()
	{
		for (FDev& D : Devs)
		{
			if (D.Device)
			{
				D.Device->Unacquire();
				D.Device->Release();
			}
		}
		if (DI)
		{
			DI->Release();
		}
	}

	static BOOL CALLBACK EnumCb(LPCDIDEVICEINSTANCEW Inst, LPVOID Ctx)
	{
		TArray<DIDEVICEINSTANCEW>* Out = static_cast<TArray<DIDEVICEINSTANCEW>*>(Ctx);
		Out->Add(*Inst);
		return DIENUM_CONTINUE;
	}
};

FDirectInputDevices::FDirectInputDevices()
	: Impl(MakeUnique<FImpl>())
{
	HRESULT Hr = DirectInput8Create(GetModuleHandleW(nullptr), DIRECTINPUT_VERSION, IID_IDirectInput8W,
		reinterpret_cast<void**>(&Impl->DI), nullptr);
	if (FAILED(Hr))
	{
		Impl->DI = nullptr;
		UE_LOG(LogTemp, Warning, TEXT("DirectInput8Create failed (0x%08x): wheels/joysticks unavailable"), (uint32)Hr);
		return;
	}
	Enumerate();
	::UINT Count = 0;
	GetRawInputDeviceList(nullptr, &Count, sizeof(RAWINPUTDEVICELIST));
	LastRawDeviceCount = int32(Count);
}

FDirectInputDevices::~FDirectInputDevices() = default;

void FDirectInputDevices::Reconnect()
{
	for (FImpl::FDev& D : Impl->Devs)
	{
		D.Device->Unacquire();
		D.Device->Release();
	}
	Impl->Devs.Reset();
	Enumerate();
}

void FDirectInputDevices::Enumerate()
{
	if (!Impl->DI)
	{
		return;
	}
	TArray<DIDEVICEINSTANCEW> Found;
	Impl->DI->EnumDevices(DI8DEVCLASS_GAMECTRL, &FImpl::EnumCb, &Found, DIEDFL_ATTACHEDONLY);

	// Drop devices that disappeared.
	for (int32 i = Impl->Devs.Num() - 1; i >= 0; --i)
	{
		const bool bStill = Found.ContainsByPredicate([&](const DIDEVICEINSTANCEW& F) { return F.guidInstance == Impl->Devs[i].Instance; });
		if (!bStill)
		{
			Impl->Devs[i].Device->Unacquire();
			Impl->Devs[i].Device->Release();
			Impl->Devs.RemoveAt(i);
		}
	}

	HWND Hwnd = GetActiveWindow();
	if (!Hwnd)
	{
		Hwnd = GetForegroundWindow();
	}

	for (const DIDEVICEINSTANCEW& F : Found)
	{
		if (Impl->Devs.ContainsByPredicate([&](const FImpl::FDev& D) { return D.Instance == F.guidInstance; }))
		{
			continue;
		}
		IDirectInputDevice8W* Dev = nullptr;
		if (FAILED(Impl->DI->CreateDevice(F.guidInstance, &Dev, nullptr)) || !Dev)
		{
			continue;
		}
		Dev->SetDataFormat(&c_dfDIJoystick2);
		if (Hwnd)
		{
			Dev->SetCooperativeLevel(Hwnd, DISCL_BACKGROUND | DISCL_NONEXCLUSIVE);
		}
		FImpl::FDev D;
		D.Device = Dev;
		D.Instance = F.guidInstance;
		// Name + USB ids, so profiles also match wheels whose driver reports only "44F B677"
		// (Thrustmaster T150: vendor 044F, product B677).
		D.Name = FString::Printf(TEXT("%s [%04X:%04X]"), F.tszProductName, LOWORD(F.guidProduct.Data1), HIWORD(F.guidProduct.Data1));
		static const DWORD Offsets[FJoyDeviceState::NumAxes] = {
			DIJOFS_X, DIJOFS_Y, DIJOFS_Z, DIJOFS_RX, DIJOFS_RY, DIJOFS_RZ, DIJOFS_SLIDER(0), DIJOFS_SLIDER(1) };
		for (int32 a = 0; a < FJoyDeviceState::NumAxes; ++a)
		{
			DIPROPRANGE Range;
			Range.diph.dwSize = sizeof(DIPROPRANGE);
			Range.diph.dwHeaderSize = sizeof(DIPROPHEADER);
			Range.diph.dwHow = DIPH_BYOFFSET;
			Range.diph.dwObj = Offsets[a];
			Range.lMin = -10000;
			Range.lMax = 10000;
			D.bAxisPresent[a] = SUCCEEDED(Dev->SetProperty(DIPROP_RANGE, &Range.diph));
			// No driver deadzone; we apply our own.
			DIPROPDWORD Dz;
			Dz.diph.dwSize = sizeof(DIPROPDWORD);
			Dz.diph.dwHeaderSize = sizeof(DIPROPHEADER);
			Dz.diph.dwHow = DIPH_BYOFFSET;
			Dz.diph.dwObj = Offsets[a];
			Dz.dwData = 0;
			Dev->SetProperty(DIPROP_DEADZONE, &Dz.diph);
		}
		Dev->Acquire();
		UE_LOG(LogTemp, Log, TEXT("DirectInput device: %s"), *D.Name);
		Impl->Devs.Add(D);
	}
}

void FDirectInputDevices::Poll(float DeltaSeconds)
{
	// Full DirectInput enumeration takes ~100 ms and ran every 3 s: the whole game hung briefly, the chase camera
	// jumped closer (Henry, tour video). Now a cheap raw-input device count is checked every 2 s, and DirectInput
	// only enumerates again when that count changes (a wheel or joystick plugged in or out).
	EnumerateTimer += DeltaSeconds;
	if (EnumerateTimer > 2.f)
	{
		EnumerateTimer = 0.f;
		::UINT Count = 0;
		GetRawInputDeviceList(nullptr, &Count, sizeof(RAWINPUTDEVICELIST));
		if (int32(Count) != LastRawDeviceCount)
		{
			LastRawDeviceCount = int32(Count);
			Enumerate();
		}
	}
	Devices.SetNum(Impl->Devs.Num());
	for (int32 i = 0; i < Impl->Devs.Num(); ++i)
	{
		FImpl::FDev& D = Impl->Devs[i];
		FJoyDeviceState& S = Devices[i];
		S.Name = D.Name;
		FMemory::Memcpy(S.bAxisPresent, D.bAxisPresent, sizeof(S.bAxisPresent));
		DIJOYSTATE2 Js;
		HRESULT Hr = D.Device->Poll();
		if (FAILED(Hr))
		{
			D.Device->Acquire();
			D.Device->Poll();
		}
		Hr = D.Device->GetDeviceState(sizeof(DIJOYSTATE2), &Js);
		if (FAILED(Hr))
		{
			D.Device->Acquire();
			S.bConnected = false;
			D.bLive = false;
			D.LiveTime = S.LiveTime = 0.f;
			continue;
		}
		S.bConnected = true;
		const LONG Raw[FJoyDeviceState::NumAxes] = { Js.lX, Js.lY, Js.lZ, Js.lRx, Js.lRy, Js.lRz, Js.rglSlider[0], Js.rglSlider[1] };
		for (int32 a = 0; a < FJoyDeviceState::NumAxes; ++a)
		{
			S.Axes[a] = D.bAxisPresent[a] ? FMath::Clamp(Raw[a] / 10000.f, -1.f, 1.f) : 0.f;
		}
		// all axes exactly 0: no report from the device yet
		for (int32 a = 0; a < FJoyDeviceState::NumAxes; ++a) if (S.Axes[a] != 0.f) D.bLive = true;
		if (D.bLive) D.LiveTime += DeltaSeconds;
		S.LiveTime = D.LiveTime;
		for (int32 b = 0; b < FJoyDeviceState::NumButtons; ++b)
		{
			S.Buttons[b] = (Js.rgbButtons[b] & 0x80) != 0;
		}
		const DWORD Pov = Js.rgdwPOV[0];
		S.Pov = (LOWORD(Pov) == 0xFFFF) ? -1 : int32(Pov / 100);
	}
}

#else

struct FDirectInputDevices::FImpl {};
FDirectInputDevices::FDirectInputDevices() : Impl(MakeUnique<FImpl>()) {}
FDirectInputDevices::~FDirectInputDevices() = default;
void FDirectInputDevices::Enumerate() {}
void FDirectInputDevices::Reconnect() {}
void FDirectInputDevices::Poll(float) {}

#endif
