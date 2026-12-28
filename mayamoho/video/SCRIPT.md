# Video script (about 4 minutes)

For the narrator. **Use your own voice, or written captions. An AI voice is forbidden.** Put it in your own words.
The organisers said the approach, real-world thinking and human input matter more than the score. That is the thread here:
*run the fleet like a real dispatcher would, and only trust what holds up on maps we have not seen.*

## Before recording

1. Get the branch `mayamoho/bot`, open a terminal in the repo folder and run `python -m http.server 8123`.
2. Slides: `http://localhost:8123/mayamoho/video/slides.html`. Press F11, then the right arrow for the next slide.
3. Viewer: `http://localhost:8123/viewer/index.html`. Press **V** for Presentation Mode and L for labels.
4. Side-by-side shots: `...` menu, **Compare runs**, load slot A and slot B from `mayamoho/replays/`.
5. Do not use the yellow **Sample** button. It is a built-in demo with 4 orders and an invented score.

## 1. Strategy (0:00 to 1:00)

| Show | Say |
|:--|:--|
| Slide 1 | "The starter bot scores 151 on the public maps, because almost every drone crashes. Ours scores 674 with no crashes there." |
| Slide 2 | "One CRITICAL order is worth about six STANDARD ones, and a late one earns only a third. So the question is the one a real dispatcher has: which jobs should the whole fleet do, and which should it leave?" |
| Slide 3 | "We plan the whole fleet together. Every drone has a queue of trips, and every order competes for the best place in it." |
| Slide 3 | "A good dispatcher keeps one drone ready, not three. We found three full drones refusing the same urgent order, each waiting for something better. Now one stays picky and the spare ones take the job." |
| Slide 3 | "The fleet is chosen before we see any cargo. Heavy lifters need charging pads and short distances, so we bring more of them only when the map offers both. That is worth about 37 points on heavy-cargo maps." |

## 2. Replay (1:00 to 2:30)

**Shot A. Compare Mode, Frontier Relay, ticks 27 to 65.** Slot A `starter_pub_04.json`, slot B `final_pub_04.json`.

- "On the right, at tick 27 our SCOUT D11 scans the recon zone and reveals eight hidden orders."
- "At tick 39 two SCOUTs, D08 and D09, each load two CRITICAL orders. All four arrive on time by tick 51, and by tick 61 all eight hidden orders are delivered on time."
- "On the left, six of the starter's ten drones crash between ticks 46 and 62. They take jobs without checking the way home."

**Shot B. Same replay on its own, ticks 52 to 86, follow D07_S.**

- "This SCOUT can't make the long trip on one battery. It lands at the middle hub with its cargo, recharges at tick 64, and delivers both orders on time by tick 86."

**Shot C. Compare Mode, Cold Chain Surge, ticks 88 to 136.** Slot A `before_blackout_fix_pub_03.json`, slot B `final_pub_03.json`.

- "This is a mistake we found by watching our own replay. At tick 90 the centre hub loses power. On the left, our earlier version lands four drones there almost empty, and they are stuck until tick 135."
- "On the right is the final version. It treats a dark hub as a trap for a drained drone. Between ticks 90 and 160 it delivers 42 orders instead of 28. Several improvements contributed to that."
- At ticks 126 to 129, D10_S: "Here it bends around the active no-fly zone instead of crossing it."

## 3. Unseen maps (2:30 to 3:30)

| Show | Say |
|:--|:--|
| Slide 4 | "Most of the score comes from maps nobody has seen, so we built our own: seven kinds, based on what the guide announces. We used some to find ideas, others to accept or reject them, and at the end we checked 28 fresh maps we had not tuned on. No crashes there." |
| Slide 4 | "We also turned down points on a public map. The fleet rule costs 16 points on Valley Ops, but it wins on fresh copies of that map and on heavy cargo, so we kept it. Nothing in the bot depends on a map name or a hub ID." |
| Slide 4 | "And we tried to break it: hurricane wind, every hub dark at once, a no-fly zone on top of a hub. No crashes in those twenty tests." |
| Slide 5 | "How much is left? A test version that knows every order from the start gains only about 38 points more. And even unlimited drones that leave instantly would only reach about 900, because cold-chain cargo loses value on the way." |

## 4. Limits (3:30 to 4:00)

| Show | Say |
|:--|:--|
| Slide 6 | "Long hauls are still our weakest. Most heavy orders stay behind. A storm surge can be announced after a drone has already left. And our test maps are our own guess." |
| Slide 6 | "We used AI coding agents for code, simulations and tests." Then name your own decisions. Say only what is true for you, for example: building simulated hidden maps to judge the private score, merging two plans into one, asking which deliveries fail instead of tuning numbers, refusing to overfit to the public maps. |

## Check before uploading

- [ ] Between 3 and 5 minutes
- [ ] A human voice or captions, no AI voice
- [ ] The link opens in a private browser window without signing in
- [ ] The scores shown are 690.85, 690.57, 735.94 and 638.44, the same as the submitted file
