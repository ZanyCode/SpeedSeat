# The fight on foot on Isla Tormenta

Tobi, 31.12.: "Then build fps fighting on the island after getting out of the plane. Make it fun and arcade-y, especially it should feel
satisfying to hit an enemy. Each hit should have visual and audio feedback."

**This is a game and need not be realistic.** Toy-like made-up weapons, made-up numbers tuned only for fun. No real weapon names, makers or
data, no research into real weapons. Adventure-comic tone: **no blood, no wounds, no dead**. Who is knocked out tumbles over, sees stars, sits
dazed with a small white flag. Rules of `ARTIST.md` and `FORT.md` apply (own files, `git commit -- <paths>`, ssf.py, 40 fps on Niedrig).

## How it plays
- Starts when the player is **on foot on the island** and the garrison "verteidigt sich" and has not given up **on the ground** yet. This also holds
  after all six launchers are disabled: disabled launchers make the landing safe, the ground fight comes when he gets out. While he is in a
  vehicle on the ground nobody shoots. With the peaceful garrison, or once won, everything is as friendly as today. "Werfer wieder aufstellen" starts both anew.
- 3 s of grace beside the aircraft ("Sie haben dich gesehen!"), then the first squad. Soldiers come out of the doors, run from cover to cover,
  stand up, aim for a good half second (glint, shout), then shoot slow bright balls one can side-step. At most 10 up at a time, at most 3 aim at once,
  they miss on purpose at first and when he is not looking at them. Three waves (8, 12, 16: with 2 heavies, at the end the officer), then the rest gives up: hands up,
  white sheets, cheers. A round takes 4 to 6 minutes.
- **Player**: health comes back after 4 s without a hit. At zero: soft fade, "Aua!", he wakes up beside his aircraft, knocked-out enemies stay out.
- **Weapons**: *Knatterbüchse* (Rifle): automatic, 30 rounds, exact in short bursts, 4 body hits or 2 to the head. *Donnerbüchse* (Blunderbuss): 6 shots,
  8 balls each, huge kick, throws a near enemy off his feet. *Knallkokosnuss* (Coconut): thrown in an arc, bounces once, bangs after 2 s, 4 m;
  3 pieces, one more for every combo of three. Unlimited reserve, only reloading.
- **Keys on foot**: left mouse button fires, right one aims, wheel or 1 / 2 changes, F throws, R reloads (only while the fight runs; restart is in the menu),
  Shift runs, Space jumps, G gets in. Keys free for binding stay in the controls page.
- **Aim help**: shots that pass within about 1.2 degrees of an enemy bend onto him; slower turning of the view over an enemy. Mouse without smoothing.

## What makes a hit satisfying (the heart of it, everybody's job)
Within **one frame** of the shot, all of these together: a crisp dry tick in the ears (2D, louder than the shot, pitch rises with the combo), the hit marker at the crosshair
(white; head yellow and larger; knock-out red with a short outward snap), a burst of bright sparks and cloth dust at the point, the enemy jerks away from the shot and grunts,
the number of points jumps out of him. **Head**: a clear bell "ding", the helmet flies off spinning and clanks on the ground. **Knock-out**: a deep
soft thump under the tick, 0.12 s of slow motion (0.05 s in a row of quick ones), the body tumbles along the shot, stars circle, "K.O.!" and the combo counter grows. **Last of a wave**: 0.6 s
slow motion, brass chord. A miss is quieter and different: impact by material. The weapon itself: strong recoil that returns by itself, muzzle flash, cases, light on the surroundings.
Nothing may hide the next enemy: effects are bright and gone in under half a second.

## Where what is
| file | what |
|---|---|
| `Source/SpeedSeatFlight/FootTypes.h`, `FootRules.*` | the rules as plain C++ without Unreal's world: weapons, enemies, waves, health, combo, slow motion. All numbers to tune are at the top of `FootRules.h` |
| `FootFight.*` | puts them into the world: input, traces, ground, camera (kick, sights, falling over), computer player |
| `FootFigures.cpp`, `FootFx.cpp`, `FootHud.cpp` | soldiers, helmets and the weapon in the hands; everything a shot or hit sets off (sprites, sounds); displays |
| `FootState.*` | copy of the state and events for others to listen to |
| `Tools/fort_people_foot.py` | seven clips of the soldiers (`foot_*`), always the last rows; place of the weapon in their hands = `GunOf` in `FootFigures.cpp` |
| `Tools/build_foot_models.py`, `Content/Python/import_foot_models.py` | weapons, hands, coconut, helmet into `/Game/Flight/Fort/Foot` |
| `Tools/make_foot_audio.py` | all sounds, `Content/Data/audio/fort_foot_*.ssad`; loudness in `FortSound.cpp`, `Foot[]` |
| `Tools/foot_desk/` | `play.cpp` plays the rules without Unreal, `pics.py <name> [seconds] [every] [from]` lets the computer player fight in the game and makes a sheet of pictures |

Hooks elsewhere are small: `CessnaPawn.cpp` (view, keys), `WalkPawn.cpp` (`WalkEye`, `StandAt`, `TurnWalk`), `FlightHUD.cpp`, `FortEffects.cpp` (sprites), `FortLife.cpp`
(the peaceful crowd is indoors meanwhile), `FortSound.*` (`PlayFoot`), `ControlRows.h`.

Tests: `-aircraft=zufuss -footfight` starts at the camp, `-footpilot` also plays; `-footpics=<dir> -footevery=<s> -footfor=<s>`. Always with `-telemetryport=20999`. `-aircraft=cessna -landcheck -footpilot` plays the whole visit (land, get out, be knocked out, wake up beside the aircraft, win, fly off), `-footcost` shows what soldiers and hands cost.
After new clips: `blender -b -P Tools/build_fort_people.py -- --bones` (all figures, 10 minutes), then `import_fort_people.py`; `Tools/out/fort_people` must be complete before.

## Open
See the list in the thread's memory note `foot-combat.md`; not yet done: speed on Niedrig, a person's judgement of sound and difficulty, a package.
