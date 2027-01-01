#include "FlightControls.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/PlatformFileManager.h"

namespace
{
	const FName NPitch("pitch"), NRoll("roll"), NYaw("yaw"), NThrottle("throttle"), NBrake("brake"), NBrakeL("brake_left"), NBrakeR("brake_right");
	constexpr float MoveThreshold = 0.04f;

	FString StripValue(FString V)
	{
		V.TrimStartAndEndInline();
		if (V.Len() >= 2 && V.StartsWith(TEXT("\"")) && V.EndsWith(TEXT("\"")))
		{
			V = V.Mid(1, V.Len() - 2);
		}
		return V;
	}

	FString StripComment(const FString& Line)
	{
		bool bQuote = false;
		for (int32 i = 0; i < Line.Len(); ++i)
		{
			const TCHAR C = Line[i];
			if (C == '"') bQuote = !bQuote;
			if ((C == ';' || C == '#') && !bQuote) return Line.Left(i);
		}
		return Line;
	}

	bool IsPedal(FName T) { return T == NThrottle || T == NBrake || T == NBrakeL || T == NBrakeR; }

	bool IsT150(const FString& Name)
	{
		for (const TCHAR* S : { TEXT("T150"), TEXT("TMX"), TEXT("044F:B677"), TEXT("044F:B67F") }) if (Name.Contains(S)) return true;
		return Name.Contains(TEXT("Thrustmaster")) && Name.Contains(TEXT("150"));
	}

	FString ButtonName(const FString& Value, const FString& Device)
	{
		if (Value == TEXT("pov_up")) return TEXT("Steuerkreuz hoch");
		if (Value == TEXT("pov_down")) return TEXT("Steuerkreuz runter");
		if (Value == TEXT("pov_left")) return TEXT("Steuerkreuz links");
		if (Value == TEXT("pov_right")) return TEXT("Steuerkreuz rechts");
		if (IsT150(Device) && Value == TEXT("0")) return TEXT("Wippe links");
		if (IsT150(Device) && Value == TEXT("1")) return TEXT("Wippe rechts");
		return TEXT("Knopf ") + Value;
	}

	FString AxisLabel(int32 Axis, const FString& Device)
	{
		if (IsT150(Device))
		{
			// which pedal sits on Y and which on Rz differs (controls.ini files from before 2026-12-26 have them the other way round), so no "Gaspedal" here
			if (Axis == 0) return TEXT("Lenkrad drehen");
			if (Axis == 1 || Axis == 5) return FString::Printf(TEXT("Pedal (Achse %s)"), FJoyDeviceState::AxisName(Axis));
		}
		return FString(TEXT("Achse ")) + FJoyDeviceState::AxisName(Axis);
	}

	FString KeyName(const FKey& K)
	{
		static const TMap<FKey, FString> L = {
			{ EKeys::LeftShift, TEXT("Shift links") }, { EKeys::RightShift, TEXT("Shift rechts") },
			{ EKeys::LeftControl, TEXT("Strg links") }, { EKeys::RightControl, TEXT("Strg rechts") },
			{ EKeys::LeftAlt, TEXT("Alt") }, { EKeys::RightAlt, TEXT("Alt Gr") },
			{ EKeys::Add, TEXT("Num +") }, { EKeys::Subtract, TEXT("Num -") }, { EKeys::Multiply, TEXT("Num *") },
			{ EKeys::Divide, TEXT("Num /") }, { EKeys::Decimal, TEXT("Num ,") },
			{ EKeys::BackSpace, TEXT("Rücktaste") }, { EKeys::SpaceBar, TEXT("Leertaste") }, { EKeys::Enter, TEXT("Enter") },
			{ EKeys::Tab, TEXT("Tab") }, { EKeys::CapsLock, TEXT("Feststelltaste") }, { EKeys::Escape, TEXT("Esc") },
			{ EKeys::Home, TEXT("Pos1") }, { EKeys::End, TEXT("Ende") }, { EKeys::PageUp, TEXT("Bild hoch") }, { EKeys::PageDown, TEXT("Bild runter") },
			{ EKeys::Insert, TEXT("Einfg") }, { EKeys::Delete, TEXT("Entf") },
			{ EKeys::Up, TEXT("Pfeil hoch") }, { EKeys::Down, TEXT("Pfeil runter") }, { EKeys::Left, TEXT("Pfeil links") }, { EKeys::Right, TEXT("Pfeil rechts") },
			{ EKeys::Comma, TEXT("Komma") }, { EKeys::Period, TEXT("Punkt") } };
		const FString* S = L.Find(K);
		return S ? *S : K.GetDisplayName(false).ToString();
	}

	/** Keys that can be bound: no mouse, gamepad or touch; not the ones the game or Windows needs itself. */
	const TArray<FKey>& BindableKeys()
	{
		static const TArray<FKey> Keys = []
		{
			TArray<FKey> All, Out;
			EKeys::GetAllKeys(All);
			for (const FKey& K : All)
			{
				if (!K.IsBindableInBlueprints() || K.IsMouseButton() || K.IsGamepadKey() || K.IsTouch() || K.IsGesture() || K.IsAnalog()) continue;
				if (K == EKeys::AnyKey || K == EKeys::Escape || K == EKeys::F11 || K == EKeys::Tilde || K == EKeys::Caret
					|| K == EKeys::LeftCommand || K == EKeys::RightCommand || K == EKeys::MouseScrollUp || K == EKeys::MouseScrollDown) continue;
				Out.Add(K);
			}
			return Out;
		}();
		return Keys;
	}

	bool ParseBool(const FString& V)
	{
		return V.Equals(TEXT("true"), ESearchCase::IgnoreCase) || V == TEXT("1") || V.Equals(TEXT("yes"), ESearchCase::IgnoreCase);
	}
}

/** Can both do something in the same vehicle? The weapons of the Eurofighter and the Apache may share a key or a button with what it does not have. */
static bool Collide(FName A, FName B)
{
	static const TSet<FName> Weapons = { "fire_missile", "fire_cannon", "flares" }, NotInJet = { "jump", "trim_up", "trim_down", "elevator_centre" };
	return !(Weapons.Contains(A) && NotInJet.Contains(B)) && !(Weapons.Contains(B) && NotInJet.Contains(A));
}

const TArray<FName>& FFlightControlsInput::AxisTargets()
{
	static TArray<FName> T = { NRoll, NPitch, NYaw, NThrottle, NBrake, NBrakeL, NBrakeR };
	return T;
}

const TArray<FName>& FFlightControlsInput::ButtonActions()
{
	static TArray<FName> A = {
		"elevator_up", "elevator_down", "elevator_centre", "yaw_left", "yaw_right", "flaps_down", "flaps_up",
		"brake", "parking_brake", "trim_up", "trim_down", "camera_next", "toggle_hud", "reset", "pause",
		"pitch_up", "pitch_down", "roll_left", "roll_right", "throttle_up", "throttle_down", "throttle_reset", "brake_left", "brake_right", "look", "view_up", "view_down", "wheel_reset", "toggle_legend", "map_toggle", "jump", "use", "use_car", "fire_missile", "fire_cannon", "flares" };
	return A;
}

FString FFlightControlsInput::ActionLabel(FName Action)
{
	static const TMap<FName, FString> L = {
		{ NRoll, TEXT("Querruder") }, { NPitch, TEXT("Höhenruder") }, { NYaw, TEXT("Seitenruder") }, { NThrottle, TEXT("Gas") },
		{ NBrake, TEXT("Bremse") }, { NBrakeL, TEXT("Bremse links") }, { NBrakeR, TEXT("Bremse rechts") },
		{ "roll_left", TEXT("nach links neigen") }, { "roll_right", TEXT("nach rechts neigen") },
		{ "pitch_down", TEXT("Nase runter") }, { "pitch_up", TEXT("Nase hoch") },
		{ "elevator_down", TEXT("Höhenruder runter stellen") }, { "elevator_up", TEXT("Höhenruder hoch stellen") }, { "elevator_centre", TEXT("Höhenruder zur Mitte") },
		{ "yaw_left", TEXT("Seitenruder links") }, { "yaw_right", TEXT("Seitenruder rechts") },
		{ "trim_down", TEXT("Trimmung runter") }, { "trim_up", TEXT("Trimmung hoch") },
		{ "throttle_down", TEXT("weniger Gas") }, { "throttle_up", TEXT("mehr Gas") }, { "throttle_reset", TEXT("Gas folgt wieder dem Pedal") },
		{ "flaps_up", TEXT("Klappen / Fahrwerk ein") }, { "flaps_down", TEXT("Klappen / Fahrwerk aus") }, { "parking_brake", TEXT("Parkbremse") },
		{ "camera_next", TEXT("Kamera wechseln") }, { "toggle_hud", TEXT("Instrumente an / aus") }, { "toggle_legend", TEXT("Alle Tasten anzeigen") }, { "map_toggle", TEXT("Karte") },
		{ "view_down", TEXT("Sitz runter") }, { "view_up", TEXT("Sitz hoch") }, { "reset", TEXT("Neustart auf der Piste") }, { "pause", TEXT("Menü") },
		{ "wheel_reset", TEXT("Lenkrad neu einlernen") }, { "look", TEXT("Blick geradeaus") },
		{ "jump", TEXT("Springen") }, { "use", TEXT("Aussteigen / einsteigen / Modellflugzeug") },
		{ "use_car", TEXT("Ferngesteuertes Auto") },
		{ "fire_missile", TEXT("Rakete abfeuern") }, { "fire_cannon", TEXT("Bordkanone") }, { "flares", TEXT("Täuschfackeln") } };
	const FString* S = L.Find(Action);
	return S ? *S : Action.ToString();
}

FString FFlightControlsInput::ConfigPath() const
{
	if (!ConfigFile.IsEmpty()) return ConfigFile;
	return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("controls.ini"));
}

FString FFlightControlsInput::DefaultConfigText()
{
	return TEXT(
"; SpeedSeat Flight (Unreal) - controls\n"
"; Delete this file to get the defaults back. Esc -> Steuerung shows every connected device\n"
"; with live axis / button numbers and lets you bind by moving an axis or pressing a button.\n"
";\n"
"; [axis_*]    target = roll | pitch | yaw | throttle | brake | brake_left | brake_right (toe brakes)\n"
";             device = part of the device name, '|' = or, '+' = and (case-insensitive)\n"
";             axis   = 0..7 (X, Y, Z, Rx, Ry, Rz, Slider0, Slider1)\n"
";             invert = true/false, range = full | auto (pedal: learns whether it rests at +1 or -1)\n"
";             deadzone (0..1), expo (0..1, softer centre), sensitivity (1 = full travel)\n"
"; [buttons_*] device = ..., <action> = button numbers \"0, 5\" or pov_up / pov_down / pov_left / pov_right\n"
"; [keys]      <action> = Unreal key names, several separated by commas; none = no key\n"
";\n"
"; Actions: toggle_legend (page with all keys), elevator_up / elevator_down (sticky elevator, hold for more), elevator_centre,\n"
";          yaw_left / yaw_right, flaps_down / flaps_up, brake, parking_brake, trim_up / trim_down,\n"
";          camera_next, toggle_hud, map_toggle, reset, pause, pitch_up / pitch_down, roll_left / roll_right,\n"
";          throttle_up / throttle_down, throttle_reset (latch mode), brake_left / brake_right (toe brakes),\n"
";          use (get out / in), jump (on foot; there W A S D are pitch_* and roll_*, running is throttle_up),\n"
";          fire_cannon, fire_missile, flares (Eurofighter near Isla Tormenta; may share a key or button with jump, trim_*, elevator_centre)\n"
"\n"
"[general]\n"
"auto_rudder = auto          ; auto = on when a wheel (no rudder axis) is used, on, off\n"
"key_axis_rate = 2.5         ; keyboard pitch/roll/yaw: travel per second\n"
"key_axis_return = 3.5       ; ... and back to centre\n"
"key_throttle_rate = 0.4\n"
"wheel_steers_ground = true  ; the wheel steers the nose wheel on the ground\n"
"wheel_rudder_air = false    ; the wheel also moves the rudder in the air (coordinated turns); off = rudder only from the buttons\n"
"throttle_mode = direct      ; latch = a throttle pedal holds its highest position; throttle_down lowers, throttle_reset follows the pedal again\n"
"sticky_elevator_rate = 0.15 ; paddles: elevator travel per second when tapped\n"
"sticky_elevator_accel = 0.6 ; ... grows by this per second while held\n"
"sticky_elevator_max_rate = 1.0\n"
"\n"
"[keys]\n"
"pitch_down = W\n"
"pitch_up = S\n"
"roll_left = A\n"
"roll_right = D\n"
"yaw_left = Q\n"
"yaw_right = E\n"
"throttle_up = LeftShift, Add\n"
"throttle_down = LeftControl, Subtract\n"
"flaps_down = F\n"
"flaps_up = V\n"
"brake = B\n"
"brake_left = Comma\n"
"brake_right = Period\n"
"throttle_reset = BackSpace\n"
"parking_brake = P\n"
"trim_up = Home\n"
"trim_down = End\n"
"camera_next = C\n"
"reset = R\n"
"toggle_hud = H\n"
"toggle_legend = F1         ; page with all keys\n"
"map_toggle = M             ; large map\n"
"elevator_up = PageUp\n"
"elevator_down = PageDown\n"
"elevator_centre = Insert\n"
"view_up = Up               ; seat height in the cockpit (saved)\n"
"view_down = Down\n"
"jump = SpaceBar            ; on foot; radio-controlled car: handbrake\n"
"use = G                    ; get out of the standing vehicle, get in again\n"
"fire_cannon = SpaceBar     ; Eurofighter near Isla Tormenta (on foot the same key jumps)\n"
"fire_missile = X\n"
"flares = Y\n"
"use_car = T                ; on foot: the radio-controlled car\n"
"wheel_reset = L            ; find the wheel again, learn the pedals again\n"
"\n"
"; ---- Thrustmaster T150 / TMX (DirectInput) ----\n"
"[axis_t150_wheel]\n"
"target = roll\n"
"device = \"T150|Thrustmaster+150|TMX|044F:B677|044F:B67F\"\n"
"axis = 0\n"
"deadzone = 0.01\n"
"expo = 0.3\n"
"sensitivity = 2.5          ; full aileron at 40 % of the wheel travel\n"
"\n"
"[axis_t150_gas]\n"
"target = throttle\n"
"device = \"T150|Thrustmaster+150|TMX|044F:B677|044F:B67F\"\n"
"axis = 5\n"
"range = auto\n"
"deadzone = 0.02\n"
"\n"
"[axis_t150_brake]\n"
"target = brake\n"
"device = \"T150|Thrustmaster+150|TMX|044F:B677|044F:B67F\"\n"
"axis = 1\n"
"range = auto\n"
"deadzone = 0.04\n"
"\n"
"[buttons_t150]\n"
"device = \"T150|Thrustmaster+150|TMX|044F:B677|044F:B67F\"\n"
"; Paddles: button 0 = left, 1 = right (T150). Henry's choice since 2026-12-26: right = nose up, left = nose down.\n"
"; If nose up / down feel the wrong way round, just swap the two numbers below.\n"
"elevator_up = 1            ; right paddle: nose up, sticky (hold for more); jeep: backwards\n"
"elevator_down = 0          ; left paddle: nose down, sticky; jeep: forwards\n"
"elevator_centre = 2\n"
"parking_brake = 3\n"
"toggle_hud = 4\n"
"camera_next = 5\n"
"trim_down = 6\n"
"trim_up = 7\n"
"reset = 8\n"
"pause = 9\n"
"map_toggle = 10            ; large map\n"
"fire_cannon = 7            ; Eurofighter, where trim and elevator_centre do nothing\n"
"fire_missile = 6\n"
"flares = 2\n"
"flaps_up = pov_up          ; D-pad\n"
"flaps_down = pov_down\n"
"yaw_left = pov_left        ; D-pad left / right = rudder\n"
"yaw_right = pov_right\n"
"\n"
"; ---- Any other joystick / gamepad (device = \"!...\" means: every device NOT matching) ----\n"
"[axis_any_roll]\n"
"target = roll\n"
"device = \"!T150|Thrustmaster+150|TMX|044F:B677|044F:B67F|SpaceMouse|3Dconnexion|G29|G920|Wheel\"\n"
"axis = 0\n"
"deadzone = 0.05\n"
"expo = 0.25\n"
"[axis_any_pitch]\n"
"target = pitch\n"
"device = \"!T150|Thrustmaster+150|TMX|044F:B677|044F:B67F|SpaceMouse|3Dconnexion|G29|G920|Wheel\"\n"
"axis = 1\n"
"invert = true\n"
"deadzone = 0.05\n"
"expo = 0.25\n"
"[axis_any_yaw]\n"
"target = yaw\n"
"device = \"!T150|Thrustmaster+150|TMX|044F:B677|044F:B67F|SpaceMouse|3Dconnexion|G29|G920|Wheel\"\n"
"axis = 5\n"
"deadzone = 0.08\n"
"[buttons_any]\n"
"device = \"!T150|Thrustmaster+150|TMX|044F:B677|044F:B67F|SpaceMouse|3Dconnexion|G29|G920|Wheel\"\n"
"brake = 0\n"
"camera_next = 1\n"
"flaps_down = 2\n"
"flaps_up = 3\n"
"map_toggle = 6\n"
"fire_cannon = 5\n"
"fire_missile = 4\n"
"flares = 9\n"
"\n");
}

bool FFlightControlsInput::SpecMatches(const FString& Spec, const FString& Name)
{
	if (Spec.IsEmpty())
	{
		return true;
	}
	if (Spec.StartsWith(TEXT("!")))
	{
		return !SpecMatches(Spec.RightChop(1), Name);
	}
	TArray<FString> Alts;
	Spec.ParseIntoArray(Alts, TEXT("|"));
	for (const FString& Alt : Alts)
	{
		TArray<FString> Parts;
		Alt.ParseIntoArray(Parts, TEXT("+"));
		bool bAll = Parts.Num() > 0;
		for (FString P : Parts)
		{
			P.TrimStartAndEndInline();
			if (!Name.Contains(P, ESearchCase::IgnoreCase))
			{
				bAll = false;
				break;
			}
		}
		if (bAll)
		{
			return true;
		}
	}
	return false;
}

void FFlightControlsInput::Load()
{
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *ConfigPath()))
	{
		Text = DefaultConfigText();
		FFileHelper::SaveStringToFile(Text, *ConfigPath(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
	Parse(Text);
}

void FFlightControlsInput::ResetForRespawn()
{
	KeyThrottle = 0.f;
	KeyPitch = KeyRoll = KeyYaw = 0.f;
	StickyElevator = 0.f;
	StickyHold = 0.f;
	YawButtonsRamp = 0.f;
}

void FFlightControlsInput::ResetToDefaults()
{
	IFileManager::Get().Delete(*ConfigPath());
	Load();
}

void FFlightControlsInput::Parse(const FString& Text)
{
	AxisBindings.Reset();
	ButtonBindings.Reset();
	KeyBindings.Reset();
	ActiveSource.Reset();

	TArray<FString> Lines;
	Text.ParseIntoArrayLines(Lines, false);

	struct FSection { FString Name; TArray<TPair<FString, FString>> Kv; };
	TArray<FSection> Sections;
	for (const FString& Raw : Lines)
	{
		FString L = StripComment(Raw);
		L.TrimStartAndEndInline();
		if (L.IsEmpty()) continue;
		if (L.StartsWith(TEXT("[")) && L.EndsWith(TEXT("]")))
		{
			Sections.Add({ L.Mid(1, L.Len() - 2).TrimStartAndEnd(), {} });
			continue;
		}
		FString K, V;
		if (Sections.Num() && L.Split(TEXT("="), &K, &V))
		{
			Sections.Last().Kv.Add({ K.TrimStartAndEnd().ToLower(), StripValue(V) });
		}
	}

	TArray<int32> WizardAxis, WizardButtons;
	TArray<TPair<FName, FString>> ButtonNames;     // action, device: every one named in the file, also with "none"
	TArray<TPair<FName, FString>> WizardActions;   // action, device: also those set to "none"
	TSet<FName> KeyActions;                        // every action named in [keys], also those set to "none"
	for (const FSection& S : Sections)
	{
		auto Get = [&](const TCHAR* Key, const FString& Def) {
			for (const auto& P : S.Kv) if (P.Key == Key) return P.Value;
			return Def;
		};
		const bool bWizard = S.Name.Contains(TEXT("wizard"));
		if (S.Name == TEXT("general"))
		{
			AutoRudderMode = Get(TEXT("auto_rudder"), TEXT("auto")).ToLower();
			KeyAxisRate = FCString::Atof(*Get(TEXT("key_axis_rate"), TEXT("2.5")));
			KeyAxisReturn = FCString::Atof(*Get(TEXT("key_axis_return"), TEXT("3.5")));
			KeyThrottleRate = FCString::Atof(*Get(TEXT("key_throttle_rate"), TEXT("0.4")));
	ThrottleMode = Get(TEXT("throttle_mode"), TEXT("direct")).ToLower();
	bWheelSteersGround = Get(TEXT("wheel_steers_ground"), TEXT("true")).ToLower() != TEXT("false");
	bWheelRudderAir = Get(TEXT("wheel_rudder_air"), TEXT("false")).ToLower() == TEXT("true");
	ThrottleLatch.LowerRate = KeyThrottleRate;
			StickyRate = FCString::Atof(*Get(TEXT("sticky_elevator_rate"), TEXT("0.15")));
			StickyAccel = FCString::Atof(*Get(TEXT("sticky_elevator_accel"), TEXT("0.6")));
			StickyMaxRate = FCString::Atof(*Get(TEXT("sticky_elevator_max_rate"), TEXT("1.0")));
		}
		else if (S.Name == TEXT("keys"))
		{
			for (const auto& P : S.Kv)
			{
				KeyActions.Add(FName(*P.Key));
				TArray<FString> Keys;
				P.Value.ParseIntoArray(Keys, TEXT(","));
				for (FString K : Keys)
				{
					K.TrimStartAndEndInline();
					const FKey Key{ FName(*K) };
					if (Key.IsValid())
					{
						KeyBindings.Add({ FName(*P.Key), Key });
					}
				}
			}
		}
		else if (S.Name.StartsWith(TEXT("axis")))
		{
			FAxisBinding B;
			B.Target = FName(*Get(TEXT("target"), TEXT("")).ToLower());
			B.DeviceSpec = Get(TEXT("device"), TEXT(""));
			B.Axis = FCString::Atoi(*Get(TEXT("axis"), TEXT("0")));
			B.bInvert = ParseBool(Get(TEXT("invert"), TEXT("false")));
			B.bAutoRange = Get(TEXT("range"), TEXT("full")).Equals(TEXT("auto"), ESearchCase::IgnoreCase);
			B.Deadzone = FCString::Atof(*Get(TEXT("deadzone"), TEXT("0.02")));
			B.Expo = FCString::Atof(*Get(TEXT("expo"), TEXT("0")));
			B.Sensitivity = FCString::Atof(*Get(TEXT("sensitivity"), TEXT("1")));
			if (AxisTargets().Contains(B.Target))
			{
				if (bWizard) WizardAxis.Add(AxisBindings.Num());
				AxisBindings.Add(B);
			}
		}
		else if (S.Name.StartsWith(TEXT("buttons")))
		{
			const FString Dev = Get(TEXT("device"), TEXT(""));
			for (const auto& P : S.Kv)
			{
				if (P.Key == TEXT("device")) continue;
				ButtonNames.Add({ FName(*P.Key), Dev });
				if (bWizard) WizardActions.Add({ FName(*P.Key), Dev });
				TArray<FString> Vals;
				P.Value.ParseIntoArray(Vals, TEXT(","));
				for (FString V : Vals)
				{
					V.TrimStartAndEndInline();
					FButtonBinding B;
					B.Action = FName(*P.Key);
					B.DeviceSpec = Dev;
					if (V.StartsWith(TEXT("pov_")))
					{
						B.PovDir = V == TEXT("pov_up") ? 0 : V == TEXT("pov_right") ? 1 : V == TEXT("pov_down") ? 2 : 3;
					}
					else if (V.IsNumeric())
					{
						B.Button = FCString::Atoi(*V);
					}
					else continue;
					if (bWizard) WizardButtons.Add(ButtonBindings.Num());
					ButtonBindings.Add(B);
				}
			}
		}
	}

	// controls.ini files written before these actions existed: the default key, unless the file uses it already
	auto AddMissingKey = [&](FName Action, const FKey& Key)
	{
		if (!KeyActions.Contains(Action) && !KeyBindings.ContainsByPredicate([&](const FKeyBinding& B) { return B.Action == Action || (B.Key == Key && Collide(B.Action, Action)); }))
		{
			KeyBindings.Add({ Action, Key });
		}
	};
	AddMissingKey("view_up", EKeys::Up);
	AddMissingKey("view_down", EKeys::Down);
	AddMissingKey("wheel_reset", EKeys::L);
	AddMissingKey("toggle_legend", EKeys::F1);
	AddMissingKey("jump", EKeys::SpaceBar);
	AddMissingKey("use", EKeys::G);
	AddMissingKey("map_toggle", EKeys::M);
	AddMissingKey("fire_cannon", EKeys::SpaceBar);
	AddMissingKey("fire_missile", EKeys::X);
	AddMissingKey("flares", EKeys::Y);
	// the same for a button of the wheel
	auto AddMissingButton = [&](FName Action, const TCHAR* Spec, int32 Button)
	{
		auto Same = [&](const FString& Dev) { return Dev.IsEmpty() || Dev == Spec || (!Dev.StartsWith(TEXT("!")) && SpecMatches(Spec, Dev)); };
		if (ButtonNames.ContainsByPredicate([&](const TPair<FName, FString>& N) { return N.Key == Action && Same(N.Value); })) return;
		if (ButtonBindings.ContainsByPredicate([&](const FButtonBinding& B) { return B.Button == Button && Same(B.DeviceSpec) && Collide(B.Action, Action); })) return;
		FButtonBinding B;
		B.Action = Action;
		B.DeviceSpec = Spec;
		B.Button = Button;
		ButtonBindings.Add(B);
	};
	const TCHAR* Wheel = TEXT("T150|Thrustmaster+150|TMX|044F:B677|044F:B67F");
	const TCHAR* Pad = TEXT("!T150|Thrustmaster+150|TMX|044F:B677|044F:B67F|SpaceMouse|3Dconnexion|G29|G920|Wheel");
	AddMissingButton("map_toggle", Wheel, 10);
	AddMissingButton("fire_cannon", Wheel, 7);
	AddMissingButton("fire_missile", Wheel, 6);
	AddMissingButton("flares", Wheel, 2);
	AddMissingButton("fire_cannon", Pad, 5);
	AddMissingButton("fire_missile", Pad, 4);
	AddMissingButton("flares", Pad, 9);
	AddMissingKey("use_car", EKeys::T);

	// Wizard bindings replace the other bindings of the same function on that device.
	TSet<int32> RemoveAxis, RemoveButtons;
	for (int32 W : WizardAxis)
	{
		for (int32 i = 0; i < AxisBindings.Num(); ++i)
		{
			if (!WizardAxis.Contains(i) && AxisBindings[i].Target == AxisBindings[W].Target
				&& SpecMatches(AxisBindings[i].DeviceSpec, AxisBindings[W].DeviceSpec))
			{
				RemoveAxis.Add(i);
			}
		}
	}
	for (const TPair<FName, FString>& W : WizardActions)
	{
		for (int32 i = 0; i < ButtonBindings.Num(); ++i)
		{
			if (!WizardButtons.Contains(i) && ButtonBindings[i].Action == W.Key
				&& SpecMatches(ButtonBindings[i].DeviceSpec, W.Value))
			{
				RemoveButtons.Add(i);
			}
		}
	}
	for (int32 i = AxisBindings.Num() - 1; i >= 0; --i) if (RemoveAxis.Contains(i)) AxisBindings.RemoveAt(i);
	for (int32 i = ButtonBindings.Num() - 1; i >= 0; --i) if (RemoveButtons.Contains(i)) ButtonBindings.RemoveAt(i);
}

float FFlightControlsInput::ShapeAxis(FAxisBinding& B, const FJoyDeviceState& D)
{
	const float Raw = D.Axes[B.Axis];
	float V = B.bInvert ? -Raw : Raw;
	if (B.Target == NThrottle || B.Target == NBrake || B.Target == NBrakeL || B.Target == NBrakeR)
	{
		if (B.bAutoRange)
		{
			V = B.Range.Update(V, D.LiveTime, LearnDelay);
		}
		else
		{
			V = (V + 1.f) * 0.5f;
		}
		V = FMath::Clamp((V - B.Deadzone) / FMath::Max(1.f - B.Deadzone, 0.01f), 0.f, 1.f);
		return V;
	}
	const float A = FMath::Abs(V);
	if (A < B.Deadzone) return 0.f;
	float N = (A - B.Deadzone) / FMath::Max(1.f - B.Deadzone, 0.01f);
	N = FMath::Clamp(N * B.Sensitivity, 0.f, 1.f);
	N = (1.f - B.Expo) * N + B.Expo * N * N * N;
	return FMath::Sign(V) * N;
}

void FFlightControlsInput::Update(float Dt, const TFunctionRef<bool(const FKey&)>& IsKeyDown)
{
	if (bReconnect)
	{
		bReconnect = false;
		Devices.Reconnect();
		LearnDelay = 2.f;            // time to take the feet off the pedals
		CalibrationTime = LearnDelay + 0.2f;
		ActiveSource.Reset();
		KeyThrottle = 0.f;
		ThrottleLatch.Reset();
		for (FAxisBinding& B : AxisBindings)
		{
			B.Range = FPedalRange();
			B.LastValue = TNumericLimits<float>::Max();
		}
	}
	CalibrationTime = FMath::Max(CalibrationTime - Dt, -3.f);
	Devices.Poll(Dt);
	const TArray<FJoyDeviceState>& Devs = Devices.GetDevices();

	if (bCapturing)
	{
		UpdateCapture(Dt, IsKeyDown);
	}

	// Held actions from keys and buttons.
	HeldLast = Held;
	Held.Reset();
	for (const FKeyBinding& K : KeyBindings)
	{
		if (IsKeyDown(K.Key)) Held.Add(K.Action);
	}
	for (const FButtonBinding& B : ButtonBindings)
	{
		for (const FJoyDeviceState& D : Devs)
		{
			if (IsBindingDown(B, D)) Held.Add(B.Action);
		}
	}
	Pressed.Reset();
	if (bCaptureEnded)
	{
		HeldLast.Append(Held);   // the key that was just bound must not trigger its new action
		bCaptureEnded = false;
	}
	if (!bCapturing)
	{
		for (const FName& H : Held)
		{
			if (!HeldLast.Contains(H)) Pressed.Add(H);
		}
	}
	else
	{
		Held.Reset();
	}

	if (Pressed.Contains("wheel_reset")) bReconnect = true;   // works in the menu too

	// Keyboard axes (spring back to centre).
	auto KeyAxis = [&](float& Val, FName Neg, FName Pos)
	{
		const float Want = (Held.Contains(Pos) ? 1.f : 0.f) - (Held.Contains(Neg) ? 1.f : 0.f);
		const float Rate = FMath::IsNearlyZero(Want) ? KeyAxisReturn : KeyAxisRate;
		Val = FMath::FInterpConstantTo(Val, Want, Dt, Rate);
		return !FMath::IsNearlyZero(Want);
	};
	const bool bKeyPitch = KeyAxis(KeyPitch, "pitch_down", "pitch_up");
	const bool bKeyRoll = KeyAxis(KeyRoll, "roll_left", "roll_right");
	const bool bKeyYaw = KeyAxis(KeyYaw, "yaw_left", "yaw_right");
	// latch mode with a throttle pedal: the keys lower / reset the held value instead of taking over
	bool bThrottleAxis = false;
	for (const FAxisBinding& B : AxisBindings) if (B.Target == NThrottle) for (const FJoyDeviceState& D : Devs) if (D.bConnected && SpecMatches(B.DeviceSpec, D.Name)) bThrottleAxis = true;
	const bool bLatch = ThrottleMode == TEXT("latch") && bThrottleAxis && !bDriving && !bHover;
	bool bKeyThrottle = false;
	if (!bLatch && Held.Contains("throttle_up")) { KeyThrottle += KeyThrottleRate * Dt; bKeyThrottle = true; }
	if (!bLatch && Held.Contains("throttle_down")) { KeyThrottle -= KeyThrottleRate * Dt; bKeyThrottle = true; }
	if (bDriving || bHover) KeyThrottle = Held.Contains("throttle_up") ? 1.f : 0.f;
	KeyThrottle = FMath::Clamp(KeyThrottle, 0.f, 1.f);

	// Device axes: last moved source wins.
	TMap<FName, float> Values;
	Values.Add(NPitch, KeyPitch);
	Values.Add(NRoll, KeyRoll);
	Values.Add(NYaw, KeyYaw);
	Values.Add(NThrottle, KeyThrottle);
	Values.Add(NBrake, Held.Contains("brake") ? 1.f : 0.f);
	Values.Add(NBrakeL, Held.Contains("brake_left") ? 1.f : 0.f);
	Values.Add(NBrakeR, Held.Contains("brake_right") ? 1.f : 0.f);
	if (bKeyPitch) ActiveSource.Add(NPitch, -1);
	if (bKeyRoll) ActiveSource.Add(NRoll, -1);
	if (bKeyYaw) ActiveSource.Add(NYaw, -1);
	if (bKeyThrottle) ActiveSource.Add(NThrottle, -1);

	// auto-rudder: decided by the device that currently gives the roll input (critic R2-4)
	int32 RollDev = -1;
	TSet<int32> YawDevs;
	for (int32 i = 0; i < AxisBindings.Num(); ++i)
	{
		FAxisBinding& B = AxisBindings[i];
		for (const FJoyDeviceState& D : Devs)
		{
			if (!D.bConnected || !SpecMatches(B.DeviceSpec, D.Name) || B.Axis < 0 || B.Axis >= FJoyDeviceState::NumAxes) continue;
			const float V = ShapeAxis(B, D);
			if (B.LastValue == TNumericLimits<float>::Max())
			{
				B.RefValue = V;
			}
			B.LastValue = V;
			if (FMath::Abs(V - B.RefValue) > MoveThreshold)
			{
				ActiveSource.Add(B.Target, i);
				B.RefValue = V;
			}
			const int32* Src = ActiveSource.Find(B.Target);
			if (Src && *Src == i)
			{
				Values.Add(B.Target, V);
				B.RefValue = V;
			}
			const int32 DevIdx = int32(&D - Devs.GetData());
			if (B.Target == NRoll && (RollDev < 0 || (Src && *Src == i))) RollDev = DevIdx;
			if (B.Target == NYaw && D.bAxisPresent[B.Axis]) YawDevs.Add(DevIdx);
			break;
		}
	}
	// Brake: the stronger of key and pedal.
	if (Held.Contains("brake")) Values.Add(NBrake, 1.f);

	// Sticky elevator (paddles / PageUp / PageDown): position stays where you leave it.
	const bool bUp = Held.Contains("elevator_up"), bDown = Held.Contains("elevator_down");
	if (bUp != bDown)
	{
		StickyHold += Dt;
		const float Rate = bSpringElevator ? 1.2f : FMath::Min(StickyRate + StickyAccel * StickyHold, StickyMaxRate);
		StickyElevator = FMath::Clamp(StickyElevator + (bUp ? 1.f : -1.f) * Rate * Dt, -1.f, 1.f);
	}
	else
	{
		StickyHold = 0.f;
		if (bSpringElevator) StickyElevator = FMath::FInterpConstantTo(StickyElevator, 0.f, Dt, 3.f);
	}
	if (bDriving || (Pressed.Contains("elevator_centre") && !bSpringElevator)) StickyElevator = 0.f;      // jet: springs back by itself, and the button may throw flares

	// D-pad / key rudder is a held action, ramped like the keyboard axes (no jolt in the seat).
	const float YawWant = (Held.Contains("yaw_right") ? 1.f : 0.f) - (Held.Contains("yaw_left") ? 1.f : 0.f);
	YawButtonsRamp = FMath::FInterpConstantTo(YawButtonsRamp, YawWant, Dt, FMath::IsNearlyZero(YawWant) ? KeyAxisReturn : KeyAxisRate);
	const float YawButtons = YawButtonsRamp;

	Pitch = FMath::Clamp(Values[NPitch] + StickyElevator, -1.f, 1.f);
	Roll = FMath::Clamp(Values[NRoll], -1.f, 1.f);
	Yaw = FMath::Clamp(Values[NYaw] + YawButtons, -1.f, 1.f);
	Throttle = FMath::Clamp(Values[NThrottle], 0.f, 1.f);
	Brake = FMath::Clamp(Values[NBrake], 0.f, 1.f);
	BrakeLeft = FMath::Clamp(FMath::Max(Values[NBrakeL], Held.Contains("brake_left") ? 1.f : 0.f), 0.f, 1.f);
	BrakeRight = FMath::Clamp(FMath::Max(Values[NBrakeR], Held.Contains("brake_right") ? 1.f : 0.f), 0.f, 1.f);
	if (bLatch) Throttle = ThrottleLatch.Update(Throttle, Dt, Held.Contains("throttle_down"), Pressed.Contains("throttle_reset"));
	else ThrottleLatch.Held = Throttle;
	TrimRate = (Held.Contains("trim_up") ? 1.f : 0.f) - (Held.Contains("trim_down") ? 1.f : 0.f);

	if (AutoRudderMode == TEXT("on")) bAutoRudder = true;
	else if (AutoRudderMode == TEXT("off")) bAutoRudder = false;
	else
	{
		const int32* RollSrc = ActiveSource.Find(NRoll);
		const bool bRollFromDevice = RollDev >= 0 && !(RollSrc && *RollSrc < 0);
		bAutoRudder = bRollFromDevice && !YawDevs.Contains(RollDev);
	}
}

// ------------------------------------------------------------------ binding wizard ---

void FFlightControlsInput::BeginCapture(FName Target, ECapture Kind)
{
	bCapturing = true;
	CaptureKind = Kind;
	CaptureTargetName = Target;
	CaptureTime = 0.f;
	CaptureRest.Reset();
	LastCaptureText.Reset();
}

void FFlightControlsInput::EndCapture(const FString& Text, bool bOk)
{
	bCapturing = false;
	bCaptureEnded = true;
	LastCaptureText = Text;
	bLastCaptureOk = bOk;
}

void FFlightControlsInput::UpdateCapture(float Dt, const TFunctionRef<bool(const FKey&)>& IsKeyDown)
{
	const TArray<FJoyDeviceState>& Devs = Devices.GetDevices();
	CaptureTime += Dt;
	if (CaptureTime > CaptureTimeout)
	{
		EndCapture(TEXT("Nichts erkannt, es bleibt alles wie vorher."), false);
		return;
	}
	if (CaptureKind == ECapture::Key)
	{
		if (CaptureTime < 0.15f) return;
		for (const FKey& K : BindableKeys())
		{
			if (IsKeyDown(K))
			{
				AssignKey(CaptureTargetName, K);
				return;
			}
		}
		return;
	}
	if (CaptureRest.Num() != Devs.Num())
	{
		CaptureRest.Reset();
		for (const FJoyDeviceState& D : Devs)
		{
			CaptureRest.Add(TArray<float>(D.Axes, FJoyDeviceState::NumAxes));
		}
		return;
	}
	if (CaptureTime < 0.3f)
	{
		return; // let the user release the button that opened the capture
	}
	for (int32 d = 0; d < Devs.Num(); ++d)
	{
		const FJoyDeviceState& D = Devs[d];
		if (CaptureKind == ECapture::Button)
		{
			for (int32 b = 0; b < FJoyDeviceState::NumButtons; ++b)
			{
				if (D.Buttons[b])
				{
					AssignButton(CaptureTargetName, D.Name, FString::FromInt(b));
					return;
				}
			}
			if (D.Pov >= 0)
			{
				AssignButton(CaptureTargetName, D.Name, D.Pov < 45 || D.Pov >= 315 ? TEXT("pov_up") : D.Pov < 135 ? TEXT("pov_right") : D.Pov < 225 ? TEXT("pov_down") : TEXT("pov_left"));
				return;
			}
		}
		else
		{
			int32 Best = -1;
			float BestDev = 0.3f;
			for (int32 a = 0; a < FJoyDeviceState::NumAxes; ++a)
			{
				if (!D.bAxisPresent[a]) continue;
				const float Dev = FMath::Abs(D.Axes[a] - CaptureRest[d][a]);
				if (Dev > BestDev) { BestDev = Dev; Best = a; }
			}
			if (Best >= 0 && BestDev > 0.5f)
			{
				const float Delta = D.Axes[Best] - CaptureRest[d][Best];
				TArray<FString> Lines = {
					FString::Printf(TEXT("target = %s"), *CaptureTargetName.ToString()),
					FString::Printf(TEXT("device = \"%s\""), *D.Name),
					FString::Printf(TEXT("axis = %d"), Best) };
				if (IsPedal(CaptureTargetName))
				{
					Lines.Add(TEXT("range = auto"));
					Lines.Add(TEXT("deadzone = 0.03"));
				}
				else
				{
					// Moved towards "positive" (right / nose up / yaw right): keep the sign. The feel stays as it was on this device.
					const FAxisBinding* Old = AxisBindings.FindByPredicate([&](const FAxisBinding& B) { return B.Target == CaptureTargetName && SpecMatches(B.DeviceSpec, D.Name); });
					Lines.Add(FString::Printf(TEXT("invert = %s"), Delta < 0.f ? TEXT("true") : TEXT("false")));
					Lines.Add(FString::Printf(TEXT("deadzone = %g"), Old ? Old->Deadzone : 0.02f));
					Lines.Add(FString::Printf(TEXT("expo = %g"), Old ? Old->Expo : 0.f));
					Lines.Add(FString::Printf(TEXT("sensitivity = %g"), Old ? Old->Sensitivity : 1.f));
				}
				FString Note;
				for (const FAxisBinding& B : AxisBindings)
				{
					if (B.Target != CaptureTargetName && B.Axis == Best && SpecMatches(B.DeviceSpec, D.Name)) Note = FString::Printf(TEXT(" Achtung: steuert auch „%s“."), *ActionLabel(B.Target));
				}
				AppendWizardLines(FString::Printf(TEXT("axis_wizard_%s"), *CaptureTargetName.ToString()), Lines);
				EndCapture(FString::Printf(TEXT("Gespeichert: %s = %s.%s"), *ActionLabel(CaptureTargetName), *AxisLabel(Best, D.Name), *Note), true);
				return;
			}
		}
	}
}

void FFlightControlsInput::AssignKey(FName Action, const FKey& Key)
{
	TMap<FName, TArray<FKey>> Changes;
	Changes.Add(Action, { Key });
	FString Note;
	for (const FKeyBinding& B : KeyBindings)
	{
		if (B.Key != Key || B.Action == Action || !Collide(B.Action, Action)) continue;
		TArray<FKey> Rest = KeysOf(B.Action);
		Rest.Remove(Key);
		Changes.Add(B.Action, Rest);
		Note += Rest.Num() ? FString::Printf(TEXT(" Vorher bei „%s“."), *ActionLabel(B.Action)) : FString::Printf(TEXT(" Achtung: „%s“ hat jetzt keine Taste mehr."), *ActionLabel(B.Action));
	}
	WriteKeys(Changes);
	EndCapture(FString::Printf(TEXT("Gespeichert: %s = %s.%s"), *ActionLabel(Action), *KeyName(Key), *Note), true);
}

void FFlightControlsInput::AssignButton(FName Action, const FString& Device, const FString& Value)
{
	// what the other actions keep on this device
	TMap<FName, TArray<FString>> Others;
	TSet<FName> Lose;
	for (const FButtonBinding& B : ButtonBindings)
	{
		if (B.Action == Action || !SpecMatches(B.DeviceSpec, Device) || !Collide(B.Action, Action)) continue;
		TArray<FString>& Rest = Others.FindOrAdd(B.Action);
		if (BindingValue(B) == Value) Lose.Add(B.Action);
		else Rest.AddUnique(BindingValue(B));
	}
	FString Note;
	auto Write = [&](FName A, const FString& V)
	{
		AppendWizardLines(FString::Printf(TEXT("buttons_wizard_%s"), *A.ToString()),
			{ FString::Printf(TEXT("device = \"%s\""), *Device), FString::Printf(TEXT("%s = %s"), *A.ToString(), *V) });
	};
	for (const FName& L : Lose)
	{
		const TArray<FString>& Rest = Others[L];
		Write(L, Rest.Num() ? FString::Join(Rest, TEXT(", ")) : TEXT("none"));
		Note += Rest.Num() ? FString::Printf(TEXT(" Vorher bei „%s“."), *ActionLabel(L)) : FString::Printf(TEXT(" Achtung: „%s“ hat am Lenkrad jetzt keinen Knopf mehr."), *ActionLabel(L));
	}
	Write(Action, Value);
	EndCapture(FString::Printf(TEXT("Gespeichert: %s = %s.%s"), *ActionLabel(Action), *ButtonName(Value, Device), *Note), true);
}

void FFlightControlsInput::WriteKeys(const TMap<FName, TArray<FKey>>& Changes)
{
	FString Text;
	FFileHelper::LoadFileToString(Text, *ConfigPath());
	TArray<FString> In, Out;
	Text.ParseIntoArrayLines(In, false);
	auto LineOf = [&](FName Action)
	{
		TArray<FString> Names;
		for (const FKey& K : Changes[Action]) Names.Add(K.ToString());
		return FString::Printf(TEXT("%s = %s"), *Action.ToString(), Names.Num() ? *FString::Join(Names, TEXT(", ")) : TEXT("none"));
	};
	TSet<FName> Written;
	bool bInKeys = false;
	int32 KeysAt = -1;
	for (const FString& Raw : In)
	{
		const FString T = StripComment(Raw).TrimStartAndEnd();
		if (T.StartsWith(TEXT("[")))
		{
			bInKeys = T == TEXT("[keys]");
			Out.Add(Raw);
			if (bInKeys) KeysAt = Out.Num();
			continue;
		}
		FString K, V;
		if (bInKeys && T.Split(TEXT("="), &K, &V))
		{
			const FName Action(*K.TrimStartAndEnd().ToLower());
			if (Changes.Contains(Action))
			{
				if (!Written.Contains(Action)) Out.Add(LineOf(Action));
				Written.Add(Action);
				continue;
			}
		}
		Out.Add(Raw);
	}
	if (KeysAt < 0)
	{
		Out.Add(TEXT("[keys]"));
		KeysAt = Out.Num();
	}
	for (const auto& C : Changes) if (!Written.Contains(C.Key)) Out.Insert(LineOf(C.Key), KeysAt);
	FFileHelper::SaveStringToFile(FString::Join(Out, TEXT("\n")), *ConfigPath(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	Load();
}

// ------------------------------------------------------------------ what is bound ---

bool FFlightControlsInput::IsBindingDown(const FButtonBinding& B, const FJoyDeviceState& D)
{
	if (!D.bConnected || !SpecMatches(B.DeviceSpec, D.Name)) return false;
	if (B.Button >= 0 && B.Button < FJoyDeviceState::NumButtons) return D.Buttons[B.Button];
	if (B.PovDir < 0 || D.Pov < 0) return false;
	return FMath::Abs(((D.Pov - B.PovDir * 90) % 360 + 540) % 360 - 180) <= 45;
}

FString FFlightControlsInput::BindingValue(const FButtonBinding& B)
{
	static const TCHAR* Pov[4] = { TEXT("pov_up"), TEXT("pov_right"), TEXT("pov_down"), TEXT("pov_left") };
	return B.PovDir >= 0 ? FString(Pov[B.PovDir & 3]) : FString::FromInt(B.Button);
}

TArray<FString> FFlightControlsInput::WheelNames() const
{
	TArray<FString> Out;
	for (const FJoyDeviceState& D : Devices.GetDevices())
	{
		if (D.bConnected && !SpecMatches(TEXT("SpaceMouse|3Dconnexion"), D.Name)) Out.AddUnique(D.Name);
	}
	return Out;
}

TArray<FString> FFlightControlsInput::ShownDevices() const
{
	TArray<FString> Out = WheelNames();
	if (Out.Num()) return Out;
	// the menu writes full device names, the default profiles only patterns
	auto IsName = [](const FString& S) { return !S.IsEmpty() && !S.Contains(TEXT("|")) && !S.StartsWith(TEXT("!")); };
	for (const FAxisBinding& B : AxisBindings) if (IsName(B.DeviceSpec)) Out.AddUnique(B.DeviceSpec);
	for (const FButtonBinding& B : ButtonBindings) if (IsName(B.DeviceSpec)) Out.AddUnique(B.DeviceSpec);
	if (Out.Num() == 0) Out.Add(TEXT("Thrustmaster T150"));
	return Out;
}

const TArray<FKey> FFlightControlsInput::KeysOf(FName Action) const
{
	TArray<FKey> Out;
	for (const FKeyBinding& B : KeyBindings) if (B.Action == Action) Out.AddUnique(B.Key);
	return Out;
}

FString FFlightControlsInput::KeyText(FName Action) const
{
	TArray<FString> Out;
	for (const FKey& K : KeysOf(Action)) Out.Add(KeyName(K));
	return FString::Join(Out, TEXT(" / "));
}

FString FFlightControlsInput::ButtonText(FName Action) const
{
	TArray<FString> Out;
	for (const FString& D : ShownDevices())
	{
		for (const FButtonBinding& B : ButtonBindings) if (B.Action == Action && SpecMatches(B.DeviceSpec, D)) Out.AddUnique(ButtonName(BindingValue(B), D));
	}
	return FString::Join(Out, TEXT(" / "));
}

FString FFlightControlsInput::AxisText(FName Target) const
{
	TArray<FString> Out;
	for (const FString& D : ShownDevices())
	{
		for (const FAxisBinding& B : AxisBindings) if (B.Target == Target && SpecMatches(B.DeviceSpec, D)) Out.AddUnique(AxisLabel(B.Axis, D));
	}
	return FString::Join(Out, TEXT(" / "));
}

TArray<FFlightControlsInput::FDouble> FFlightControlsInput::DoubleBindings() const
{
	TArray<FDouble> All;
	auto Add = [&](ECapture Kind, const FString& Name, FName Action)
	{
		if (Action == FName("throttle_reset") && !IsLatchThrottle()) return;   // does nothing in this mode
		FDouble* D = All.FindByPredicate([&](const FDouble& X) { return X.Kind == Kind && X.Name == Name; });
		if (!D) D = &All.Add_GetRef({ Kind, Name, {} });
		D->Actions.AddUnique(Action);
	};
	for (const FKeyBinding& B : KeyBindings) Add(ECapture::Key, KeyName(B.Key), B.Action);
	const TArray<FString> Shown = ShownDevices();
	for (const FString& Dev : Shown)
	{
		const FString Suffix = Shown.Num() > 1 ? FString::Printf(TEXT(" (%s)"), *Dev) : FString();
		for (const FButtonBinding& B : ButtonBindings) if (SpecMatches(B.DeviceSpec, Dev)) Add(ECapture::Button, ButtonName(BindingValue(B), Dev) + Suffix, B.Action);
		for (const FAxisBinding& B : AxisBindings) if (SpecMatches(B.DeviceSpec, Dev)) Add(ECapture::Axis, AxisLabel(B.Axis, Dev) + Suffix, B.Target);
	}
	return All.FilterByPredicate([](const FDouble& D)
	{
		for (int32 i = 0; i < D.Actions.Num(); ++i) for (int32 k = 0; k < i; ++k) if (Collide(D.Actions[i], D.Actions[k])) return true;
		return false;
	});
}

bool FFlightControlsInput::IsButtonHeld(FName Action) const
{
	for (const FButtonBinding& B : ButtonBindings)
	{
		if (B.Action != Action) continue;
		for (const FJoyDeviceState& D : Devices.GetDevices()) if (IsBindingDown(B, D)) return true;
	}
	return false;
}

bool FFlightControlsInput::AxisPosition(FName Target, float& Out) const
{
	for (const FAxisBinding& B : AxisBindings)
	{
		if (B.Target != Target || B.Axis < 0 || B.Axis >= FJoyDeviceState::NumAxes) continue;
		for (const FJoyDeviceState& D : Devices.GetDevices())
		{
			if (!D.bConnected || !SpecMatches(B.DeviceSpec, D.Name)) continue;
			Out = B.bInvert ? -D.Axes[B.Axis] : D.Axes[B.Axis];
			return true;
		}
	}
	return false;
}

void FFlightControlsInput::SetGeneralOption(const FString& Key, const FString& Value)
{
	FString Text;
	FFileHelper::LoadFileToString(Text, *ConfigPath());
	TArray<FString> Lines;
	Text.ParseIntoArrayLines(Lines, false);
	bool bInGeneral = false, bDone = false;
	int32 GeneralAt = -1;
	for (int32 i = 0; i < Lines.Num(); ++i)
	{
		const FString T = Lines[i].TrimStartAndEnd();
		if (T.StartsWith(TEXT("["))) { bInGeneral = T == TEXT("[general]"); if (bInGeneral) GeneralAt = i; continue; }
		FString K, V;
		if (bInGeneral && T.Split(TEXT("="), &K, &V) && K.TrimStartAndEnd() == Key)
		{
			Lines[i] = FString::Printf(TEXT("%s = %s"), *Key, *Value);
			bDone = true;
		}
	}
	if (!bDone)
	{
		if (GeneralAt < 0) { Lines.Insert(TEXT("[general]"), 0); GeneralAt = 0; }
		Lines.Insert(FString::Printf(TEXT("%s = %s"), *Key, *Value), GeneralAt + 1);
	}
	FFileHelper::SaveStringToFile(FString::Join(Lines, TEXT("\n")), *ConfigPath(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	Load();
}

void FFlightControlsInput::AppendWizardLines(const FString& Section, const TArray<FString>& Lines)
{
	FString Text;
	FFileHelper::LoadFileToString(Text, *ConfigPath());
	TArray<FString> In;
	Text.ParseIntoArrayLines(In, false);
	TArray<FString> Out;
	bool bSkip = false;
	const FString Header = FString::Printf(TEXT("[%s]"), *Section);
	for (const FString& L : In)
	{
		const FString T = L.TrimStartAndEnd();
		if (T.StartsWith(TEXT("[")))
		{
			bSkip = T == Header;
		}
		if (!bSkip) Out.Add(L);
	}
	while (Out.Num() && Out.Last().TrimStartAndEnd().IsEmpty()) Out.Pop();
	Out.Add(TEXT(""));
	Out.Add(TEXT("; Written by Esc -> Steuerung -> Zuweisen (replaces the other bindings of this function on that device)"));
	Out.Add(Header);
	Out.Append(Lines);
	Out.Add(TEXT(""));
	FFileHelper::SaveStringToFile(FString::Join(Out, TEXT("\n")), *ConfigPath(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	Load();
}
