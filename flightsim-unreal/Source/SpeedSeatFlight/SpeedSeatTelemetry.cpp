#include "SpeedSeatTelemetry.h"
#include "FlightModel.h"
#include "Sockets.h"
#include "SocketSubsystem.h"
#include "IPAddress.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Math/UnrealMathUtility.h"
#include "HAL/Runnable.h"
#include "HAL/RunnableThread.h"
#include "HAL/PlatformProcess.h"
#include "Misc/ScopeLock.h"

class FSpeedSeatTelemetry::FSendThread : public FRunnable
{
public:
	explicit FSendThread(FSpeedSeatTelemetry& InOwner) : Owner(InOwner) {}
	virtual uint32 Run() override
	{
		const double Period = 1.0 / FMath::Max(Owner.RateHz, 1.f);
		double Next = FPlatformTime::Seconds();
		while (!bStop)
		{
			Next += Period;
			const double Wait = Next - FPlatformTime::Seconds();
			if (Wait > 0.0) FPlatformProcess::SleepNoStats(float(Wait));
			else if (Wait < -Period) Next = FPlatformTime::Seconds();   // after a stall send one packet, no burst (P2)
			Owner.SendLatest();
		}
		return 0;
	}
	virtual void Stop() override { bStop = true; }
	TAtomic<bool> bStop{ false };

private:
	FSpeedSeatTelemetry& Owner;
};

namespace
{
	constexpr int32 F1HeaderSize = 29;
	constexpr int32 F1CarMotionSize = 60;
	constexpr int32 F1NumCars = 22;
	constexpr float TelemetryFadeTime = 1.f;
	constexpr float TeleportDistanceCm = 5000.f;

	template <typename T>
	void Put(TArray<uint8>& P, int32 Offset, T Value)
	{
		// Windows / x64 is little endian like the F1 packets.
		FMemory::Memcpy(P.GetData() + Offset, &Value, sizeof(T));
	}

	int16 Unit16(float V) { return int16(FMath::Clamp(V, -1.f, 1.f) * 32767.f); }

	FString TelemetrySettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }
}

FSpeedSeatTelemetry::FSpeedSeatTelemetry()
{
	Packet.SetNumZeroed(F1HeaderSize + F1CarMotionSize * F1NumCars);
	SessionUid = (uint64(FMath::Rand()) << 32) ^ uint64(FMath::Rand()) ^ uint64(FPlatformTime::Cycles64());
	LoadSettings();
	FParse::Value(FCommandLine::Get(), TEXT("telemetryport="), Port);   // test runs: any port but the seat's, not saved

	ISocketSubsystem* Ss = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	if (Ss)
	{
		Socket = Ss->CreateSocket(NAME_DGram, TEXT("SpeedSeatTelemetry"), false);
		Addr = Ss->CreateInternetAddr();
		bool bValid = false;
		Addr->SetIp(*Host, bValid);
		Addr->SetPort(Port);
		// bind to the loopback adapter when the seat backend runs on this PC: an unbound socket is bound to all
		// adapters on the first send, and Windows then asks for a firewall exception on the first start (critic R23)
		if (Socket && bValid && Host.StartsWith(TEXT("127.")))
		{
			TSharedRef<FInternetAddr> Local = Ss->CreateInternetAddr();
			bool bLocalValid = false;
			Local->SetIp(TEXT("127.0.0.1"), bLocalValid);
			Local->SetPort(0);
			if (!Socket->Bind(*Local))
			{
				UE_LOG(LogTemp, Warning, TEXT("SpeedSeat telemetry: could not bind to 127.0.0.1"));
			}
		}
		if (!bValid)
		{
			UE_LOG(LogTemp, Warning, TEXT("SpeedSeat telemetry: invalid host '%s'"), *Host);
		}
	}
	if (Socket)
	{
		Sender = new FSendThread(*this);
		SenderThread = FRunnableThread::Create(Sender, TEXT("SpeedSeatTelemetrySend"), 0, TPri_AboveNormal);
	}
}

void FSpeedSeatTelemetry::SendLatest()
{
	TArray<uint8> P;
	const double Now = FPlatformTime::Seconds();
	{
		FScopeLock L(&ReadyLock);
		// nothing new for half a second (game paused in the debugger, loading): send nothing rather than stale data
		if (Ready.Num() == 0 || Now - ReadyTime > 0.5) return;
		P = Ready;
		// one frame late, linear between the last two samples (no extrapolation)
		const double Span = ReadyTime - ReadyPrevTime;
		if (ReadyPrev.Num() == Ready.Num() && Span > 1e-4 && Span < 0.25)
		{
			const float A = float(FMath::Clamp((Now - Span - ReadyPrevTime) / Span, 0.0, 1.0));
			const int32 O = F1HeaderSize;
			auto Lerp = [&](int32 Off)
			{
				float X0, X1;
				FMemory::Memcpy(&X0, ReadyPrev.GetData() + O + Off, 4);
				FMemory::Memcpy(&X1, Ready.GetData() + O + Off, 4);
				const float X = X0 + (X1 - X0) * A;
				FMemory::Memcpy(P.GetData() + O + Off, &X, 4);
			};
			for (int32 Off = 0; Off < 24; Off += 4) Lerp(Off);       // position, velocity
			for (int32 Off = 36; Off < 60; Off += 4) Lerp(Off);      // g-forces, yaw, pitch, roll
		}
	}
	// own session time and frame id per packet (P3)
	if (SendStart == 0.0) SendStart = Now;
	const float St = float(Now - SendStart);
	const uint32 F = SendCount++;
	FMemory::Memcpy(P.GetData() + 15, &St, 4);
	FMemory::Memcpy(P.GetData() + 19, &F, 4);
	FMemory::Memcpy(P.GetData() + 23, &F, 4);
	int32 Sent = 0;
	bLastSendOk = Socket->SendTo(P.GetData(), P.Num(), Sent, *Addr) && Sent == P.Num();
}

FSpeedSeatTelemetry::~FSpeedSeatTelemetry()
{
	if (SenderThread)
	{
		SenderThread->Kill(true);       // calls Stop() and waits
		delete SenderThread;
		SenderThread = nullptr;
	}
	delete Sender;
	Sender = nullptr;
	if (Socket)
	{
		Socket->Close();
		ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(Socket);
		Socket = nullptr;
	}
}

void FSpeedSeatTelemetry::SaveMenuSettings() const
{
	// only the values the menu changes, the rest of [telemetry] stays as the user wrote it
	const FString Path = TelemetrySettingsPath();
	FConfigFile Cfg;
	Cfg.Read(Path);
	Cfg.SetString(TEXT("telemetry"), TEXT("enabled"), bEnabled ? TEXT("true") : TEXT("false"));
	Cfg.SetFloat(TEXT("telemetry"), TEXT("strength"), Strength);
	Cfg.Dirty = true;
	Cfg.Write(Path);
}

void FSpeedSeatTelemetry::LoadSettings()
{
	const FString Path = TelemetrySettingsPath();
	FConfigFile Cfg;
	Cfg.Read(Path);
	const TCHAR* S = TEXT("telemetry");
	if (!Cfg.Contains(S))
	{
		Cfg.SetString(S, TEXT("enabled"), TEXT("true"));
		Cfg.SetString(S, TEXT("host"), *Host);
		Cfg.SetInt64(S, TEXT("port"), Port);
		Cfg.SetFloat(S, TEXT("rate_hz"), RateHz);
		Cfg.SetFloat(S, TEXT("pitch_gain"), PitchGain);
		Cfg.SetFloat(S, TEXT("roll_gain"), RollGain);
		Cfg.SetFloat(S, TEXT("longitudinal_force_gain"), LongitudinalForceGain);
		Cfg.SetFloat(S, TEXT("lateral_force_gain"), LateralForceGain);
		Cfg.SetString(S, TEXT("invert_pitch"), TEXT("false"));
		Cfg.SetString(S, TEXT("invert_roll"), TEXT("false"));
		Cfg.SetFloat(S, TEXT("touchdown_gain"), TouchdownGain);
		Cfg.SetFloat(S, TEXT("buffet_gain"), BuffetGain);
		Cfg.Dirty = true;
		Cfg.Write(Path);
		return;
	}
	bool B = true;
	if (Cfg.GetBool(S, TEXT("enabled"), B)) bEnabled = B;
	Cfg.GetString(S, TEXT("host"), Host);
	Cfg.GetInt(S, TEXT("port"), Port);
	Cfg.GetFloat(S, TEXT("rate_hz"), RateHz);
	RateHz = FMath::Clamp(RateHz, 10.f, 120.f);
	Cfg.GetFloat(S, TEXT("pitch_gain"), PitchGain);
	Cfg.GetFloat(S, TEXT("roll_gain"), RollGain);
	Cfg.GetFloat(S, TEXT("longitudinal_force_gain"), LongitudinalForceGain);
	Cfg.GetFloat(S, TEXT("lateral_force_gain"), LateralForceGain);
	Cfg.GetFloat(S, TEXT("touchdown_gain"), TouchdownGain);
	Cfg.GetFloat(S, TEXT("buffet_gain"), BuffetGain);
	// the first defaults (0.12 / 0.06) were below what the seat can make felt: migrate untouched values
	if (FMath::IsNearlyEqual(TouchdownGain, 0.12f)) TouchdownGain = 1.0f;
	if (FMath::IsNearlyEqual(BuffetGain, 0.06f)) BuffetGain = 0.6f;
	Cfg.GetFloat(S, TEXT("strength"), Strength);
	Strength = FMath::Clamp(Strength, 0.f, 1.5f);
	bool Inv = false;
	if (Cfg.GetBool(S, TEXT("invert_pitch"), Inv)) PitchSign = Inv ? -1.f : 1.f;
	if (Cfg.GetBool(S, TEXT("invert_roll"), Inv)) RollSign = Inv ? -1.f : 1.f;
}

FVector2D FSpeedSeatTelemetry::LiveCues(const FFlightModel& M) const
{
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	const FVector& A = Lp2; // filtered specific force, g, body NED (x fwd, y right, z down)
	const float Longitudinal = (A.X * LongitudinalForceGain + FMath::Sin(FMath::DegreesToRadians(Pitch)) * PitchGain) * PitchSign;
	// Lateral cue with the F1 sign convention (as the Godot version since 2026-11-29), so the
	// backend side-tilt setting that is right for F1 ("Reverse") is right here too.
	const float Lateral = (-A.Y * LateralForceGain + FMath::Sin(FMath::DegreesToRadians(Roll)) * RollGain) * RollSign;
	// touchdown bump (nose-down jolt) and stall buffet on top
	const float Buffet = M.StallWarning > 0.3f && !M.bOnGround ? BuffetGain * M.StallWarning * FMath::Sin(BuffetPhase) : 0.f;
	return FVector2D(Lateral + Buffet * 0.7f, Longitudinal - Bump + Buffet) * Strength;
}

void FSpeedSeatTelemetry::Tick(float Dt, const FFlightModel& Model, bool bLive, bool bPaused, const FVector& PosUe)
{
	if (!Socket)
	{
		return;
	}
	if (!bWarmedUp)
	{
		// The first seconds load and compile in the background: one frame took 2.1 s, more hung for up to 0.2 s (laptop
		// test 2026-12-24), and the seat jerked with them. Send nothing until the game has run smoothly for a moment.
		const double Now = FPlatformTime::Seconds();
		if (FirstTick == 0.0) FirstTick = SmoothSince = Now;
		else if (Now - LastTick > WarmUpMaxFrame) SmoothSince = Now;
		LastTick = Now;
		if (Now - SmoothSince < WarmUpSmoothTime && Now - FirstTick < WarmUpLimit) return;
		bWarmedUp = true;
		bPausedState = true;   // starts like after a pause: fades in from neutral
	}
	if (bPaused)
	{
		// Esc menu: no packets at all (Henry 2026-12-06), so the seat stays where it is instead of being driven
		// to neutral. Drop the prepared samples, otherwise the sender thread would repeat them for another 0.5 s.
		if (!bPausedState)
		{
			bPausedState = true;
			FScopeLock L(&ReadyLock);
			Ready.Reset();
			ReadyPrev.Reset();
		}
		LastLateral = LastLongitudinal = 0.f;
		return;
	}
	if (bPausedState)
	{
		// back from the pause: fade in from neutral over the fade time, like after a reset
		bPausedState = false;
		From = Out = FVector2D::ZeroVector;
		Fade = 0.f;
		bLiveState = bLive;
	}
	if (!bEnabled)
	{
		// "Sitz: aus" fades the seat to neutral over the fade time, then stops sending (P3)
		if (OffTime > TelemetryFadeTime + 0.2f) return;
		OffTime += Dt;
		bLive = false;
	}
	else if (OffTime > 0.f)
	{
		// switched on again: start the filters fresh and fade in
		OffTime = 0.f;
		Lp1 = Lp2 = FVector(0, 0, -1);
		From = FVector2D::ZeroVector;
		Fade = 0.f;
		bLiveState = !bLive;
	}
	SessionTime += Dt;
	// filter the felt acceleration (Godot: 2 x 10 Hz)
	const float Alpha = Dt / (Dt + 1.f / (2.f * PI * 10.f));
	Lp1 += (FSeatLimit::Force(Model.SpecificForceAvg) - Lp1) * Alpha;
	Lp2 += (Lp1 - Lp2) * Alpha;
	if (Model.TouchdownCount != LastTouchdowns)
	{
		LastTouchdowns = Model.TouchdownCount;
		Bump = FMath::Max(Bump, TouchdownGain * FSeatLimit::Sink(Model.LastTouchdownSink));
	}
	if (Model.ImpactCount != LastImpacts)
	{
		// hitting something: the same jolt as a hard landing, never more
		LastImpacts = Model.ImpactCount;
		Bump = FMath::Max(Bump, TouchdownGain * FSeatLimit::Sink(Model.LastImpactSpeed));
	}
	// from the first damage until the seat has faded in again after the reset
	BoundedTime = !Jet && Model.Damage.Any() ? 2.f : FMath::Max(BoundedTime - Dt, 0.f);
	Bump = FMath::FInterpTo(Bump, 0.f, Dt, 6.f);
	BuffetPhase += Dt * 2.f * PI * 8.f;
	const bool bJumped = LastPos.X == TNumericLimits<float>::Max() || FVector::Dist(PosUe, LastPos) > TeleportDistanceCm;
	LastPos = PosUe;
	if (bJumped || bLive != bLiveState)
	{
		From = Out;
		Fade = 0.f;
		bLiveState = bLive;
	}
	Fade = FMath::Min(Fade + Dt / TelemetryFadeTime, 1.f);

	// the newest packet is built every frame; FSendThread sends it at RateHz

	FVector2D Target = FVector2D::ZeroVector;
	if (Jet && bLiveState) Target = JetCues.Update(Dt, *Jet, Lp2, Bump, Strength) * FVector2D(RollSign, PitchSign);
	else JetCues.Reset();
	if (!Jet && bLiveState) Target = LiveCues(Model);
	const FVector2D Before = Out;
	const float T = FMath::SmoothStep(0.f, 1.f, Fade);
	Out = FMath::Lerp(From, Target, T);
	if (BoundedTime > 0.f && !Jet) Out = FJetSeatCues::Bounded(Dt, Before, Out);
	if (Jet)
	{
		// also while fading in and out, and after changing from the Cessna: never faster than the jet's limits
		Out.X = Before.X + FMath::Clamp(Out.X - Before.X, -FJetSeatCues::RateLat * Dt, FJetSeatCues::RateLat * Dt);
		Out.Y = Before.Y + FMath::Clamp(Out.Y - Before.Y, -FJetSeatCues::RateLong * Dt, FJetSeatCues::RateLong * Dt);
	}
	LastLateral = Out.X;
	LastLongitudinal = Out.Y;
	Send(Model, Out);
}

void FSpeedSeatTelemetry::Send(const FFlightModel& M, const FVector2D& Cues)
{
	++Frame;
	FMemory::Memzero(Packet.GetData(), Packet.Num());
	TArray<uint8>& P = Packet;
	// --- header (29 bytes) ---
	Put<uint16>(P, 0, PacketFormat);
	Put<uint8>(P, 2, 25);   // gameYear
	Put<uint8>(P, 3, 1);    // gameMajorVersion
	Put<uint8>(P, 4, 0);    // gameMinorVersion
	Put<uint8>(P, 5, 1);    // packetVersion
	Put<uint8>(P, 6, 0);    // packetId: MOTION
	Put<uint64>(P, 7, SessionUid);
	Put<float>(P, 15, SessionTime);
	Put<uint32>(P, 19, Frame);
	Put<uint32>(P, 23, Frame);
	Put<uint8>(P, 27, 0);   // playerCarIndex
	Put<uint8>(P, 28, 255); // secondaryPlayerCarIndex

	// --- car 0 motion (60 bytes), F1 world axes: x right, y up, z forward-ish ---
	auto ToF1 = [](const FVector& Ned) { return FVector(Ned.Y, -Ned.Z, Ned.X); };
	const FVector Pos = ToF1(M.PosNed);
	const FVector Vel = ToF1(M.VelWorld());
	const FVector Fwd = ToF1(M.Attitude.RotateVector(FVector(1, 0, 0)));
	const FVector Right = ToF1(M.Attitude.RotateVector(FVector(0, 1, 0)));
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	const int32 O = F1HeaderSize;
	Put<float>(P, O + 0, Pos.X);
	Put<float>(P, O + 4, Pos.Y);
	Put<float>(P, O + 8, Pos.Z);
	Put<float>(P, O + 12, Vel.X);
	Put<float>(P, O + 16, Vel.Y);
	Put<float>(P, O + 20, Vel.Z);
	Put<int16>(P, O + 24, Unit16(Fwd.X));
	Put<int16>(P, O + 26, Unit16(Fwd.Y));
	Put<int16>(P, O + 28, Unit16(Fwd.Z));
	Put<int16>(P, O + 30, Unit16(Right.X));
	Put<int16>(P, O + 32, Unit16(Right.Y));
	Put<int16>(P, O + 34, Unit16(Right.Z));
	Put<float>(P, O + 36, float(Cues.X));            // gForceLateral
	Put<float>(P, O + 40, float(Cues.Y));            // gForceLongitudinal
	Put<float>(P, O + 44, float(-FSeatLimit::Force(M.SpecificForceBody).Z));   // gForceVertical
	Put<float>(P, O + 48, FMath::DegreesToRadians(Heading));
	Put<float>(P, O + 52, FMath::DegreesToRadians(Pitch));
	Put<float>(P, O + 56, FMath::DegreesToRadians(Roll));

	FScopeLock L(&ReadyLock);
	ReadyPrev = MoveTemp(Ready);
	ReadyPrevTime = ReadyTime;
	Ready = P;
	ReadyTime = FPlatformTime::Seconds();
}
