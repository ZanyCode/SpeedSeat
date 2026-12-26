#pragma once

#include "CoreMinimal.h"

class FSocket;
class FFlightModel;
class FJetModel;
#include "JetSeatCues.h"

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
class SPEEDSEATFLIGHT_API FSpeedSeatTelemetry
{
public:
	FSpeedSeatTelemetry();
	~FSpeedSeatTelemetry();

	bool bEnabled = true;
	FString Host = TEXT("127.0.0.1");
	int32 Port = 20777;
	float RateHz = 60.f;
	float PitchGain = 25.f;
	float RollGain = 3.f;
	float LongitudinalForceGain = 5.f;
	float LateralForceGain = 3.f;
	float PitchSign = 1.f;
	/** Extra cues (0 = off): touchdown bump per m/s sink rate, stall buffet amplitude. */
	float TouchdownGain = 1.0f;   // backend scales the front cue by 0.07: 3 m/s -> ~20 % pitch pulse
	float BuffetGain = 0.6f;
	float RollSign = 1.f;
	/** Overall seat motion in the pause menu (0..1.5, 1 = as configured): scales every cue (critic R23: no setting in the game). */
	float Strength = 1.f;
	void SaveMenuSettings() const;

	float LastLongitudinal = 0.f;
	float LastLateral = 0.f;
	TAtomic<bool> bLastSendOk{ false };

	void LoadSettings();
	/** bLive = false while crashed: fade to neutral. bPaused = true while the game is paused: send nothing.
	 *  PosUe in cm (for teleport detection). */
	void Tick(float Dt, const FFlightModel& Model, bool bLive, bool bPaused, const FVector& PosUe);
	/** Set while the Eurofighter is flown: the same cues as in the Cessna, but without jumps (FJetSeatCues::Limited). */
	const FJetModel* Jet = nullptr;
	/** Set while the jeep is driven: the seat shows the forces, not the position. No jumps either. */
	bool bJeep = false;
	/** Set while the model plane is flown: leans further to the side (FJetSeatCues::ToySide). */
	bool bToy = false;

	static constexpr uint16 PacketFormat = 2172; // "Cessna 172": >= 2023 -> F1 25 layout in the backend

private:
	FSocket* Socket = nullptr;
	TSharedPtr<class FInternetAddr> Addr;
	TArray<uint8> Packet;
	float Accum = 0.f;
	uint32 Frame = 0;
	uint64 SessionUid = 0;
	float SessionTime = 0.f;
	float Fade = 1.f;
	FVector2D From = FVector2D::ZeroVector;
	FVector2D Out = FVector2D::ZeroVector;
	bool bLiveState = true;
	FVector LastPos = FVector(TNumericLimits<float>::Max());
	// 2-pole 10 Hz low-pass on the specific force (sub-step average in, no aliasing of gear springs)
	FVector Lp1 = FVector(0, 0, -1), Lp2 = FVector(0, 0, -1);
	int32 LastTouchdowns = 0;
	int32 LastImpacts = 0;
	float BoundedTime = 0.f;   // s left with the limits of the damaged aircraft
	float Bump = 0.f;
	float BuffetPhase = 0.f;

	FVector2D LiveCues(const FFlightModel& M) const;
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
	float OffTime = 0.f;          // seconds since "Sitz: aus": fade to neutral first, then stop
	bool bPausedState = false;    // game paused: the sender thread has nothing to send
	// after the start: wait until no frame took longer than WarmUpMaxFrame for WarmUpSmoothTime, at most WarmUpLimit
	static constexpr double WarmUpMaxFrame = 0.08;
	static constexpr double WarmUpSmoothTime = 3.0;
	static constexpr double WarmUpLimit = 30.0;
	bool bWarmedUp = false;
	double FirstTick = 0.0, LastTick = 0.0, SmoothSince = 0.0;
	void SendLatest();
};
