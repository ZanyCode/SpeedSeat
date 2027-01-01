# Campaign "Omas Stuhl"

Eight missions on Isla Velocidad and Isla Tormenta: the garrison has stolen the SpeedSeat that Oma Hilde invented, and is building it ten times
too large. Menu page **Kampagne**; each mission gives up to three bean tins (finished, in time, and one of its own).

| File (`Source/SpeedSeatFlight/`) | Content |
|---|---|
| `CampaignStory.cpp` | the missions and every line that is said; **to change the story only this file is needed** |
| `Campaign.*` | the rules: goals, checkpoints, failing, radar, tins, progress, the flying seat. No engine |
| `CampaignPlaces.cpp` | where everything is on the two islands |
| `CampaignHunt.h` | the last fight, with the weapons of `FortWeapons` |
| `CampaignTests.cpp` | a computer player that wins every mission, loses and repeats every step |
| `CampaignDirector.*` | connects it with the game: places the player, mood of the garrison, last fight, saving, voices, things in the level |
| `CampaignHud.cpp`, `CampaignPawn.cpp` | displays and menu page; putting the player somewhere |

- Tests without Unreal, a few seconds: `Tools/headless/run_campaign_tests.sh` (also on GitHub).
- In the game: `-campaign=<1..8 or key>` starts a mission at once (keys: `eis bohnen keller werfer kokos uboot silo finale`), console
  `campaign.skip` reaches the goal of the moment, `campaign.open` unlocks all missions. Every step and line is in the log (`Campaign: ...`).
- `-campaigntour[=<seconds>]` shows every step of a mission (`-campaign=`, otherwise all) for 6 s, puts the player at the place of the step, writes
  one line `Campaign tour: ...` for each into the log and ends the game. The guards get 24 s, and the jet stays 275 m behind the giant seat, in the middle of the picture, while it loses its spindles and falls. After the first view from
  behind it is shown from near by, 3 s each: front, side, front left spindle, back spindle. Together with `-fightpics=<folder> -fightevery=1.5` there are pictures of all of it.
- During a mission the reset key goes back to the last checkpoint. Any normal start or change of vehicle in the menu leaves the campaign.
- Progress: `settings.ini`, `[campaign] done`.

## Open: needs Unreal and the PC

Everything that is not in the tests was written without compiling it. In this order:

1. Compile. The files were only read by a plain compiler with a stand-in for the engine.
2. Go through all eight missions once with `-campaigntour`: does every start stand on the ground, free of houses, and look the right way?
3. Places that were taken from `fort_layout.json` and the heights of `make_fort.py`, not seen:
   - mission 1: the rings over the main island (height above the hills);
   - mission 3: the radio-controlled car on the secret stairs (34°) and at the blast door;
   - mission 6: the barrier on the jeep's way, and trees on the part across country to the submarine pen;
   - mission 7: the silo is open at the top, and the model plane thrown on the road north of it reaches the button.
4. Button (silo wall) and lever (submarine quay): do they stand at the wall and the quay, turned the right way?
5. The flying seat: does it lean into its curves and not out of them? Are the tins visible early enough to get out of their way? Too hard or too easy:
   `SpindleHealth`, `TinSpeed`, `BeansPerTin` in `Campaign.h`, then the tests again.
   Its size is `FFlyingSeat::Size` (4 = 38 m; models are made for 9.40 m and scaled), its lights are `ACampaignProps::Shine`: glowing edges and engines,
   blinking lamps, and one trail per spindle, blue while it is whole, red when it is nearly broken, gone afterwards.
6. Displays at 1080p and 1440p together with those of the jet and of the fight on foot; volume of the mumbled voices.
7. 40 fps on `Niedrig` in the last mission. It adds about 30 plain shapes without collision and at most 24 tins.
8. Models: `SM_CampSeat`, `SM_CampSpindle`, `SM_CampTin`, `SM_CampButton`, `SM_CampLever` in `/Game/Flight/Fort/Campaign`, made by
   `Tools/tormenta/props_campaign.py`. One that is missing is put together from plain shapes. With them: do the three spindles sit in their nuts with
   the motors outwards, do the flames start at the nozzles, do the glowing lines lie on the edges of the seat, does the button's cage leave the wall?
9. Times for the second tin (`ParTime`): the computer player needs half to three quarters of them; check with a person.
