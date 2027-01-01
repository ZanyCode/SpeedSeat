#pragma once

#include "CoreMinimal.h"
#include "Components/SynthComponent.h"
#include "GameFramework/Actor.h"
#include "EngineSound.h"
#include <atomic>
#include "FlightAudio.generated.h"

/**
 * Aircraft sounds are synthesised at runtime (48 kHz). Nature and village use field recordings where they
 * exist (FSampleBank, see CREDITS.md), otherwise synthesis:
 *  - FAircraftSoundGen: engine and propeller (FEngineSound, simulated cylinder by cylinder), wind, stall horn, buffet,
 *    tyres, flap motor, clicks, crash. Cockpit / exterior mix with distance, pan and Doppler.
 *  - FAmbientSoundGen: generative surf, jungle birds (7 species), frogs, crickets, cicadas, gulls,
 *    village (dogs, rooster, hens, hammering, voices, steel pan, church bell), waterfall, palms.
 *    Every call is a new random variant at a random time.
 *  - AFlightSoundscape: places a small pool of ambient voices at the nearest emitter points of
 *    Content/Data/sound_points.csv (written by Tools/make_island.py) around the listener.
 */

namespace FlightAudio
{
	/** Game clock (hours, 0..24) for day / night ambience and the church bell. */
	extern SPEEDSEATFLIGHT_API float GTimeOfDayHours;

	struct SPEEDSEATFLIGHT_API FVolumes
	{
		float Master = 0.9f, Engine = 1.f, Effects = 1.f, Ambience = 1.f, Ui = 0.8f;
		static FVolumes& Get();
		void Load();
		void Save() const;
	};

	struct FRng
	{
		uint32 S = 1;
		explicit FRng(uint32 Seed = 1) : S(Seed ? Seed : 1) {}
		uint32 U() { S ^= S << 13; S ^= S >> 17; S ^= S << 5; return S; }
		float F() { return (U() >> 8) * (1.f / 16777216.f); }   // 0..1
		float S11() { return F() * 2.f - 1.f; }
		float Range(float A, float B) { return A + (B - A) * F(); }
		int32 Int(int32 A, int32 B) { return A + int32(U() % uint32(B - A + 1)); }
	};

	/** RBJ biquad. */
	struct FBiquad
	{
		float B0 = 1, B1 = 0, B2 = 0, A1 = 0, A2 = 0, Z1 = 0, Z2 = 0;
		void Lp(float F, float Q, float Sr);
		void Hp(float F, float Q, float Sr);
		void Bp(float F, float Q, float Sr);          // 0 dB peak
		void Peak(float F, float Q, float Db, float Sr);
		float P(float X) { const float Y = B0 * X + Z1; Z1 = B1 * X - A1 * Y + Z2; Z2 = B2 * X - A2 * Y; return Y; }
	};

	/** Two-pole resonator: an impulse of amplitude A rings with amplitude ~A at F, decaying with Tau. */
	struct FResonator
	{
		float C1 = 0, C2 = 0, G = 0, Y1 = 0, Y2 = 0;
		void Set(float F, float Tau, float Sr);
		float P(float X) { const float Y = C1 * Y1 + C2 * Y2 + G * X; Y2 = Y1; Y1 = Y; return Y; }
	};

	struct FPink
	{
		float B0 = 0, B1 = 0, B2 = 0;
		float P(float W) { B0 = 0.99765f * B0 + W * 0.0990460f; B1 = 0.96300f * B1 + W * 0.2965164f; B2 = 0.57000f * B2 + W * 1.0526913f; return (B0 + B1 + B2 + W * 0.1848f) * 0.22f; }
	};
}

namespace FlightAudio
{
	/** One recording, 16 bit mono. The samples stay in the memory-mapped file (or Bytes, if mapping failed). */
	struct FClip
	{
		const int16* S = nullptr;           // 16 bit PCM, or
		const uint8* Packed = nullptr;      // compressed blocks (.ssad, IMA ADPCM, see Tools/compress_audio.py)
		int32 N = 0;
		TArray64<uint8> Bytes;
		static constexpr int32 BlockStep = 2048;                        // samples from block to block; neighbours share one
		static constexpr int32 BlockBytes = 4 + BlockStep / 2;
		float At(double Pos) const
		{
			const int32 I = int32(Pos);
			if (I < 0 || I + 1 >= N) return 0.f;
			const int16* P = S ? S + I : Block(I / BlockStep) + I % BlockStep;   // I and I + 1 are always in one block
			return FMath::Lerp(float(P[0]), float(P[1]), float(Pos - I)) * (1.f / 32768.f);
		}
		/** Decoded block (BlockStep + 1 samples) from a small per-thread cache; valid until this thread's next call. */
		const int16* Block(int32 Index) const;
		/** Reads From..From+Count once, so that the pages are in memory before the audio thread needs them. */
		void Touch(int64 From, int64 Count) const;
		void TouchAsync(int64 From, int64 Count) const;
	};

	/**
	 * Field recordings (Content/Data/audio/*.ssad or *.wav, mono 48 kHz, made by Tools/prepare_audio.py + compress_audio.py from
	 * free recordings, see CREDITS.md). Memory-mapped: the ambience set is ~1.1 GB, as float arrays in RAM it
	 * would be twice that. Opened on the game thread before any voice starts, never freed.
	 */
	struct SPEEDSEATFLIGHT_API FSampleBank
	{
		static FSampleBank& Get();
		void LoadAll();
		const FClip* Find(const TCHAR* Name) const { FClip* const* P = Clips.Find(FName(Name)); return P && (*P)->N > 48000 / 10 ? *P : nullptr; }
		/** All clips <Prefix><anything>, in name order ("jungle_day_" does not match the old clip "jungle_day"). */
		TArray<const FClip*> FindAll(const TCHAR* Prefix) const;
		TMap<FName, FClip*> Clips;
		bool bLoaded = false;
	};

	/**
	 * Background recording without an audible loop. With enough material: long sections (~60-135 s) of all clips in
	 * shuffled order with 4 s crossfades, none twice before every one has played. With little material (a short
	 * clip): random 5-14 s pieces with 1.5 s crossfades.
	 */
	struct FGrainBed
	{
		struct FSlot { const FClip* Clip = nullptr; int32 Start = 0, Len = 0; };
		TArray<FSlot> Slots;
		TArray<int32> Bag;
		FSlot A, B;
		float Gain = 1.f, Rate = 1.f;
		double PosA = 0.0, PosB = 0.0;
		float Fade = 1.f;            // 1 = only A
		int32 Left = 0;              // samples until the crossfade starts
		bool bFading = false, bNextReady = false;
		void Init(const TArray<const FClip*>& InClips, float InGain, float InRate, FRng& R, float Sr);
		bool IsSet() const { return Slots.Num() > 0; }
		float Next(FRng& R, float Sr);
	private:
		bool Long() const { return Slots.Num() >= 3; }
		FSlot Draw(FRng& R, float Sr);
		int32 PlayFrames(const FSlot& Sl, double Pos, FRng& R, float Sr) const;
	};

	/** The church clock: single strikes of one bell, every strike rings out while the next ones start. */
	struct FBellStrikes
	{
		struct FVoice { const FClip* Clip = nullptr; double Pos = 0.0; float Rate = 1.f, G = 0.f; };
		TArray<const FClip*> Srcs;
		FVoice V[4];
		const FClip* Last = nullptr;
		int32 Left = 0;
		float Wait = 0.f, Gap = 2.75f, Gain = 0.6f;
		void Toll(int32 Strikes, FRng& R);
		float Next(FRng& R, float Dt);
	};

	/** Recorded calls with random pauses and +-6 % pitch: one at a time, or groups of up to MaxGroup different calls. */
	struct FOneShots
	{
		TArray<const FClip*> Srcs;
		float Gain = 1.f, MinWait = 2.f, MaxWait = 12.f;
		const FClip* Cur = nullptr;
		double Pos = 0.0;
		float Rate = 1.f, Wait = 1.f, G = 1.f;
		int32 MaxGroup = 1, GroupLeft = 0;
		const FClip* Last = nullptr;
		float Next(FRng& R, float Dt);
	};
}

/** State of the aircraft for the sound, set from the game thread every frame. */
struct SPEEDSEATFLIGHT_API FAircraftSoundParams
{
	float EngineDamage = 0.f;                         // 0 whole .. 1: cylinders drop out, the block knocks
	bool bEngineDead = false;                         // no combustion, a turning engine only pumps air
	float Rpm = 0.f, Load = 0.f, IasMs = 0.f, BetaDeg = 0.f, AlphaDeg = 0.f, StallWarning = 0.f;
	bool bStalled = false, bOnGround = true, bRunway = true, bWater = false, bCrashed = false;
	float GroundSpeedMs = 0.f, Brake = 0.f, FlapRate = 0.f;
	bool bCockpit = true;
	float DistanceM = 0.f, Doppler = 1.f, Pan = 0.f;   // exterior views: camera -> aircraft
	float AspectCos = 0.f;                             // exterior views: +1 = listener ahead of the nose, 0 = beside, -1 = behind
	int32 TouchdownCount = 0;
	float TouchdownSink = 0.f;
	float Slip = 0.f;            // radio-controlled car: 0..1 sliding tyres
	int32 ImpactCount = 0;                            // the airframe hits something (m/s)
	float ImpactSpeed = 0.f;
	int32 ClickCount = 0;
	float Fade = 1.f;                                 // 0 while paused
	float VolEngine = 1.f, VolEffects = 1.f, VolMaster = 1.f;
};

class SPEEDSEATFLIGHT_API FAircraftSoundGen
{
public:
	explicit FAircraftSoundGen(float InSampleRate = 48000.f);
	/** Interleaved stereo. */
	void Render(float* Out, int32 Frames);

	FAircraftSoundParams P;
	/** Layer bits for analysis: 1 engine, 2 propeller, 4 wind, 8 stall horn + buffet, 16 ground, 32 flaps + clicks, 64 crash. */
	uint32 SoloMask = 0xffffffffu;

private:
	float Sr, Dt;
	FlightAudio::FRng R{ 0x1234567u };
	FlightAudio::FPink Pink, Pink2;
	// smoothed state
	float RpmS = 0.f, LoadS = 0.f, IasS = 0.f, DopS = 1.f, DistS = 1.f, PanS = 0.f, FadeS = 0.f, CockpitS = 1.f;
	float AspS = 0.f, HornS = 0.f, BuffetS = 0.f, RollS = 0.f, FlapS = 0.f, BrakeS = 0.f;
	// engine
	FEngineSound Engine;
	FEngineSoundParts EngineBuf[32];
	FlightAudio::FBiquad WallLp, WallBlock;   // what the firewall and the floor let through
	// wind / buffet / ground
	FlightAudio::FBiquad WindLo, WindHi, WindHi2, BuffetLp, RattleBp, RollLp, RollLp2;
	float ThumpEnv = 0.f, ThumpPh = 0.f, ThumpF = 50.f;
	// horn / flaps
	float HornPh = 0.f, HornJit = 0.f, HornTo = 0.f, HornWait = 0.f, HornLfo = 0.f, FlapPh = 0.f;
	float BufWait = 0.f, BufEnv = 0.f, BufPh = 0.f, BufF = 60.f;
	FlightAudio::FBiquad HornBp1, HornBp2, FlapLp;
	float FlapStopEnv = 0.f, PrevFlapMoving = 0.f;
	// events
	int32 LastTouchdown = -1, LastClick = -1, LastImpact = -1;
	bool bLastCrashed = false;
	float ScreechT = 1e9f, ScreechDur = 0.f, ScreechAmp = 0.f, ScreechPh = 0.f;
	float TdThump = 0.f, TdPh = 0.f, ClonkT = 1e9f, ClonkAmp = 0.f;
	float ClickEnv = 0.f, CrashT = 1e9f, CrashAmp = 1.f;
	FlightAudio::FBiquad ScreechBp, ClickHp, CrashLp;
	// output
	FlightAudio::FBiquad CabinLp, CabinBoom, AirLp[2], OutHp[2];
	float CabinFc = 0.f, AirFc = 0.f;
	void UpdateBlock(float BlockDt);
};

UENUM()
enum class EAmbientKind : uint8
{
	SurfReef, SurfBeach, SurfCliff, SurfLagoon, Jungle, DryForest, Palms, Village, Waterfall, Gulls
};

class SPEEDSEATFLIGHT_API FAmbientSoundGen
{
public:
	FAmbientSoundGen(EAmbientKind InKind, uint32 Seed, int32 InRole = 0, float InSampleRate = 48000.f);
	void Render(float* OutMono, int32 Frames);
	/** Game clock in hours (night ambience, bell). */
	float Hour = 11.f;

	enum ECall : uint8 { None, Whistle, Trill, Squawk, Coo, Chips, Kiskadee, Buzz, Coqui, Cricket, Cicada, Bark, Rooster, Cluck, Hammer, Voices, SteelPan, Bell, Gull, Kek };

private:
	struct FVoice
	{
		ECall Type = None;
		float T = 0.f, Dur = 0.f, Wait = 0.f;
		int32 Notes = 1;
		float NoteDur = 0.1f, Gap = 0.1f, F0 = 1000.f, F1 = 1000.f, F2 = 0.f, Amp = 0.2f, Rate = 20.f, Ph = 0.f, Ph2 = 0.f, Lp = 0.f;
		int32 LastSeg = -1;
		FlightAudio::FBiquad Fa, Fb;
		// steel pan / bell
		float Tempo = 110.f;
		int32 Motif[16] = {};
		int32 Step = -1;
		struct FNote { float F = 0.f, T = 1e9f, A = 0.f, Ph[4] = {}; } NoteV[6];
		int32 NextNote = 0;
	};

	EAmbientKind Kind;
	int32 Role;
	float Sr, Dt;
	FlightAudio::FRng R;
	FlightAudio::FPink Pink, Pink2;
	float Brown = 0.f;
	FlightAudio::FBiquad BedLp, BedHp, BedBp, BedLp2;
	float Swell = 0.5f, SwellTarget = 0.5f, SwellTimer = 0.f;
	float Gust = 0.3f, GustTarget = 0.3f;
	// waves
	float WaveTimer = 2.f, WaveT = 1e9f, WaveRise = 1.f, WaveDur = 4.f, WaveAmp = 0.f, BoomPh = 0.f, BoomF = 50.f;
	FlightAudio::FBiquad WaveBp, WaveHp, FizzHp;
	// lagoon lapping
	float LapT = 1e9f, LapDur = 0.1f, LapWait = 0.5f, LapAmp = 0.f;
	FlightAudio::FBiquad LapBp;
	FVoice V[4];
	float IndPitch[4] = { 1.f, 1.f, 1.f, 1.f };   // each voice slot is one individual animal
	int32 NumVoices = 2;
	int32 SetLeft = 0;   // waves come in sets
	float SetGain = 1.f;
	int32 LastBellHour = -1;
	bool bBellPending = false;
	// recordings (if present): day / night beds and recorded calls
	FlightAudio::FGrainBed RecDay, RecNight, RecDay2, RecNight2;
	FlightAudio::FOneShots RecCalls, RecMorning, RecDogs;
	FlightAudio::FBellStrikes RecBell;
	bool bRecBeds = false;
	bool bRecVillage = false;    // real voices in the village recordings: no synthetic ones
	float NightMix = 0.f, DawnMix = 0.f;
	void SetupRecordings();

	bool IsNight() const { return Hour < 5.5f || Hour > 19.3f; }
	bool IsDusk() const { return (Hour > 17.3f && Hour < 19.8f) || (Hour > 5.0f && Hour < 6.8f); }
	void StartCall(FVoice& Vc, int32 Slot);
	float RenderCall(FVoice& Vc);
	float Bed();
};

/** Spatialised mono emitter (one ambient voice of the soundscape). */
UCLASS()
class SPEEDSEATFLIGHT_API UAmbientSynth : public USynthComponent
{
	GENERATED_BODY()
public:
	void Setup(EAmbientKind InKind, uint32 Seed, int32 Role);
	void SetHour(float H) { HourAtomic = H; }
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
	EAmbientKind Kind = EAmbientKind::Jungle;
private:
	TUniquePtr<FAmbientSoundGen> Gen;
	std::atomic<float> HourAtomic{ 11.f };
	uint32 SeedV = 1;
	int32 RoleV = 0;
};

/** The two small models and the Apache have their own sound instead of an aircraft's. */
enum class ESmallSound : uint8 { None, Plane, Car, Heli };

/** The aircraft's own sound (non-spatial; distance, pan and Doppler are computed in the generator). */
UCLASS()
class SPEEDSEATFLIGHT_API UAircraftSynth : public USynthComponent
{
	GENERATED_BODY()
public:
	UAircraftSynth(const FObjectInitializer& Init);
	/** Jet: the Eurofighter sound plays instead of the Cessna's (nullptr = Cessna). */
	void SetParams(const FAircraftSoundParams& In, const struct FJetSoundParams* Jet = nullptr, ESmallSound Small = ESmallSound::None);
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
private:
	FCriticalSection Lock;
	FAircraftSoundParams Pending;
	TUniquePtr<FAircraftSoundGen> Gen;
	TSharedPtr<class FJetSoundGen> JetGen;
	TSharedPtr<class FToySoundGen> ToyGen;   // model plane
	TSharedPtr<class FRcSoundGen> RcGen;     // radio-controlled car
	TSharedPtr<class FHeliSoundGen> HeliGen; // Apache
	ESmallSound PendingSmall = ESmallSound::None;
	TSharedPtr<struct FJetSoundParams> PendingJet;
	bool bPendingJet = false;
	float JetMix = 0.f;              // 0 = Cessna, 1 = jet: short cross-fade when the aircraft is changed
	TArray<float> MixBuffer;
};

UCLASS()
class SPEEDSEATFLIGHT_API AFlightSoundscape : public AActor
{
	GENERATED_BODY()
public:
	AFlightSoundscape();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	/** 0..1 extra damping of the ambience (cockpit with the engine running). */
	float Masking = 0.f;
	bool bPaused = false;

	UPROPERTY() TArray<TObjectPtr<UAmbientSynth>> Voices;

private:
	struct FPool
	{
		EAmbientKind Kind;
		float Inner = 50.f, Falloff = 500.f, Gain = 1.f;
		TArray<FVector> Points;          // UE cm
		TArray<int32> VoiceIdx;          // into Voices
		TArray<int32> Assigned;          // point per voice (-1 = none)
	};
	TArray<FPool> Pools;
	float ReassignTimer = 0.f;
	TArray<float> VoiceFade;
	void LoadPoints();
	void Reassign(const FVector& Listener);
};
