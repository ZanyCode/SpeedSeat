#pragma once

#include "CoreMinimal.h"

class FSocket;
#include "SeatMotion.h"

/**
 * Streams the aircraft's motion to the SpeedSeat backend as an F1 25-shaped motion packet
 * (29-byte header + 22 x 60-byte CarMotionData, little endian) to UDP 127.0.0.1:20777,
 * exactly like the Godot version (flightsim/scripts/telemetry/speedseat_telemetry.gd).
 *
 * "Car-equivalent" cues: nose up = accelerating car (seat tilts back), right bank = car
 * turning left (seat lowers its right side). The jeep sends the forces of a real car instead (FJetSeatCues::Car). Gains in <Saved>/settings.ini [telemetry].
 * Crashing / resetting fades the cues to neutral over one second. While the game is paused (Esc menu) no packets
 * are sent at all, so the seat stays still; after the pause the cues fade in from neutral. The same after the start:
 * nothing is sent until the game has finished loading and runs smoothly.
 */
class SPEEDSEATFLIGHT_API FSpeedSeatTelemetry : public FSeatMotion
{
public:
	FSpeedSeatTelemetry();
	~FSpeedSeatTelemetry();

	FString Host = TEXT("127.0.0.1");
	int32 Port = 20777;
	float RateHz = 60.f;
	/** The strength of one axis in the menu, 1 = as delivered; scales the two gains of the axis together (0.1..1.5). */
	float AxisStrength(bool bPitch) const { return bPitch ? PitchGain / 25.f : RollGain / 3.f; }
	void SetAxisStrength(bool bPitch, float To);
	void SaveMenuSettings() const;

	TAtomic<bool> bLastSendOk{ false };

	void LoadSettings();
	/** bLive = false while crashed: fade to neutral. bPaused = true while the game is paused: send nothing.
	 *  PosUe in cm (for teleport detection). */
	void Tick(float Dt, const FFlightModel& Model, bool bLive, bool bPaused, const FVector& PosUe);

	static constexpr uint16 PacketFormat = 2172; // "Cessna 172": >= 2023 -> F1 25 layout in the backend

private:
	FSocket* Socket = nullptr;
	TSharedPtr<class FInternetAddr> Addr;
	TArray<uint8> Packet;
	uint32 Frame = 0;
	uint64 SessionUid = 0;
	float SessionTime = 0.f;
	void Send(const FFlightModel& M, const FVector2D& Cues);

	// Packets leave on a steady clock from their own thread (RateHz), not once per rendered frame: on Episch the frame
	// rate is 44-58 fps, so the seat got 44-58 packets/s (critic R23). The game thread only builds the newest packet.
	class FSendThread;
	FSendThread* Sender = nullptr;
	FRunnableThread* SenderThread = nullptr;
	FCriticalSection ReadyLock;
	// the last two frame samples: the sender interpolates between them one frame late (physics critic R07 P1:
	// repeating the newest one made 15-17 % duplicates at 44-58 fps, half of all packets at 30 fps)
	TArray<uint8> Ready, ReadyPrev;
	double ReadyTime = 0.0, ReadyPrevTime = 0.0;
	uint32 SendCount = 0;
	double SendStart = 0.0;
	bool bPausedState = false;    // game paused: the sender thread has nothing to send
	float PausedFor = 0.f;        // s; after 0.2 s without a packet the seat goes to the middle by itself (firmware)
	// after the start: wait until no frame took longer than WarmUpMaxFrame for WarmUpSmoothTime, at most WarmUpLimit
	static constexpr double WarmUpMaxFrame = 0.08;
	static constexpr double WarmUpSmoothTime = 3.0;
	static constexpr double WarmUpLimit = 30.0;
	bool bWarmedUp = false;
	double FirstTick = 0.0, LastTick = 0.0, SmoothSince = 0.0;
	void SendLatest();
};
