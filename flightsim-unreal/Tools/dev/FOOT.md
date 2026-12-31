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
  they miss on purpose at first and when he is not looking at them. Three waves (6, 9, 12: with 2 heavies, at the end the officer), then the rest gives up: hands up,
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

## Contract: `Source/SpeedSeatFlight/FootState.h`. Lead owns it; ask for changes in `Saved/Overhaul/fort/changes.md`.
| who | files | task |
|---|---|---|
| fort_combat | FootFight.*, FootFightTests.cpp, keys (FlightControls, ControlRows), WalkPawn hooks | phases, waves count, weapons, traces, aim help, recoil of the view, player's health, combo and points, slow motion, waking up; `-foottest=<pose>`, a computer player `-footpilot` that plays the whole round with the real rules |
| fort_life | FootEnemies.*, FootEnemyTests.cpp, FortLife hooks | who comes out where, ways (FFlGround), cover points from the map, squads, aim and miss rules, reactions to hits, giving up; draws the figures; hides the normal crowd during the fight |
| fort_people | figures, clips | clips: aim_stand, shoot_stand, aim_crouch, hide_crouch, run_gun, flinch_front/back/left/right, flinch_head, tumble_front/back/left/right (ends lying, one shot), thrown (blunderbuss), sit_dazed, hands_up, shout, get_up; the toy-like weapon in the hands (gear bit), helmet as removable gear plus a loose helmet mesh, a heavy (big, padded) and the officer with a megaphone |
| fort_vehicles | models under Content/Flight/Fort/Foot | what the player holds, seen from 40 cm: Knatterbüchse, Donnerbüchse, Knallkokosnuss, both arms with sleeves and gloves in first person, moving parts separate (bolt, magazine, hammer, drum); FootHands.*: sway, bob, recoil, reload, change, throw, aim, run; own field of view, never through walls |
| fort_effects | FootFx.*, FootSound.*, sprites, sounds | muzzle flash and light, streaks, enemy balls, hit sparks, helmet flying, stars, impacts by material, marks, coconut bang; all sounds listed above with 3 to 5 variants each, plus voices (grunts, shouts, made-up cheerful language, no real one) |
| fort_map | FootHud.cpp | crosshair with spread, hit markers, points, combo, ammunition, health edge, arrow to who shot, enemies on the minimap (only who shot or was seen), wave and win messages, short lesson of the keys at the start |

## State of this file
A first draft of 31.12., 21:20 by the thread of the military island: written, nothing of it built or tried yet. The thread "Build on-foot island combat" owns it
now and may change everything, names and table of owners included. `FootState.h` / `.cpp` belong to it; nothing uses them yet.
