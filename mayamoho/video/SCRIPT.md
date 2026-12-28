# Video script (about 4 minutes)

For the narrator. **Use your own voice, or written captions. An AI voice is forbidden.** Say it in your own words;
the text below is a guide, not something to read out stiffly.

## Before recording

1. Get the branch `mayamoho/bot`, open a terminal in the repo folder and run `python -m http.server 8123`.
2. Slides: `http://localhost:8123/mayamoho/video/slides.html`. Press F11, then the right arrow for the next slide.
3. Viewer: `http://localhost:8123/viewer/index.html`. Press **V** for Presentation Mode and L for labels.
4. For side-by-side shots: `...` menu, **Compare runs**, load slot A and slot B from `mayamoho/replays/`.
5. Do not use the yellow **Sample** button. It is a built-in demo with 4 orders and an invented score.

## 1. Strategy (0:00 to 1:00)

| Show | Say |
|:--|:--|
| Slide 1 | "The starter bot scores 151 on the public maps, because almost every drone crashes. Ours scores 664 with no crashes." |
| Slide 2 | "One CRITICAL order is worth about six STANDARD ones, and a late delivery earns only a third. So the real question is not where the nearest order is, but which jobs the whole fleet should do." |
| Slide 3 | "Our first good version picked the best single trip for each drone. We replaced it with one plan for the whole fleet: every drone has a queue of trips, and every order competes for the best place in it. That gained 11 points per map on 56 maps we had not tuned on." |
| Slide 3 | "We dropped ideas that sounded clever but lost: planning around imagined future orders, and making idle drones take cheaper jobs. And the RUNNER is our backbone. Without it we lose 65 points." |

## 2. Replay (1:00 to 2:30)

**Shot A. Compare Mode, Frontier Relay, ticks 30 to 65.** Slot A `starter_pub_04.json`, slot B `final_pub_04.json`.

- "On the left, six of the starter's ten drones crash between ticks 46 and 62. They take jobs without checking the way home."
- "On the right, at tick 33 our SCOUT D08 scans the recon zone and reveals eight hidden orders."
- "At tick 41 this RUNNER, D06, loads three of them at once. All three arrive on time by tick 60, and two are CRITICAL."
- "This SCOUT, D11, can't make the long trip on one battery, so it stops at the middle hub with its cargo, recharges at tick 49, and goes on."

**Shot B. Cold Chain Surge, ticks 122 to 130.** `final_pub_03.json`, follow D07_S.

- "The straight line crosses an active no-fly zone. D07 bends around the edge and delivers at tick 130, with no violation."

**Shot C. Compare Mode, Cold Chain Surge, ticks 88 to 136.** Slot A `before_blackout_fix_pub_03.json`, slot B `final_pub_03.json`.

- "This is a mistake we found by watching our own replay. At tick 90 the centre hub loses power. On the left, four drones land there almost empty and are stuck until tick 135."
- "We taught the planner that a dark hub is a trap for a drained drone. On the right they go elsewhere. On this map we deliver 32 orders instead of 28 between ticks 90 and 160."
- "Across our blackout maps the fix is worth about 14 points."

## 3. Unseen maps (2:30 to 3:30)

| Show | Say |
|:--|:--|
| Slide 4 | "Most of the score comes from maps we can't see, so we built our own: seven kinds, based on what the guide announces, such as small budgets, heavy cargo, blackouts and relays. We tuned on one set, chose on another, and tested on sets we had not touched." |
| Slide 4 | "Nothing in the bot depends on a map name or a hub ID. It reads the warnings and re-plans when something changes." |
| Slide 5 | "How much is left? We built a test version that sees every order from the start. Even that gains only about 47 points. So we are fairly close to the limit of this approach." |

## 4. Limits (3:30 to 4:00)

| Show | Say |
|:--|:--|
| Slide 6 | "Long-haul maps are still our weakest. We leave most heavy orders behind. A storm surge can be announced after a drone has already left. And our test maps are our own guess." |
| Slide 6 | "We used AI coding agents for code, simulations and tests." Then say honestly, in one sentence, what the team decided and checked. |

## Check before uploading

- [ ] Between 3 and 5 minutes
- [ ] A human voice or captions, no AI voice
- [ ] The link opens in a private browser window without signing in
- [ ] The scores shown are 703.83, 685.96, 706.80 and 624.84, the same as the submitted file
