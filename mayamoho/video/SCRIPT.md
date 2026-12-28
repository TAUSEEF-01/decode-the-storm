# Decode the Storm | Four-minute recording guide

Use your own voice or written captions. AI-generated voiceovers are prohibited. Adapt the wording to your team’s experience.

## Setup

1. Open [the slides](slides.html) and [Viewer](../../viewer/index.html) in separate tabs. Use F11 for full screen and the arrow keys to change slides.
2. In Viewer, select **… → Compare runs** and load the files below from [replays](../replays/). Pause with Space and step with the arrow keys. Press L for labels and V for presentation mode.
3. Use the recorded runs for all three shots. Pause briefly at the listed ticks so the audience can follow the drone IDs and cargo.

## 0:00–1:00 | Strategy and trade-offs

**Slide 1.** “The starter scored 151.51 on the public maps. Our controller scored 681 with all its drones intact. It drafts a fleet for the budget, then replans every tick as wind, orders and warnings change.”

**Slide 2.** “Scouts cover ground quickly and reveal hidden orders. Runners carry up to 7.5 kilos. Only a Heavy can take larger packages, so we reduce the value of lighter jobs by 15 percent when a Heavy bids for them. A Heavy can still take a light job when the route makes sense.”

**Slide 3.** “Every drone has a queue of trips. For a new order we try different positions in those queues. We compare the reward with flight time, charging and battery use. We check the return route and the delivery tick itself. A zone can close between arrival and delivery, and that extra six units of drain can cost us a drone.”

## 1:00–2:30 | Replay walkthrough

**Shot A — Frontier Relay, ticks 26–42.** Load `starter_pub_04.json` in A and `final_pub_04.json` in B. Pause at 28, 29, 38 and 41.

“Watch Scout D11_S on the right. At tick 28 it reveals eight orders while carrying another parcel. D09_S is waiting at the middle hub. One tick later it picks up HO004 and HO007 together. Both are critical, and it delivers them on time at ticks 38 and 41. The scan helps a second drone earn the reward.”

**Shot B — Frontier Relay, ticks 46–64.** Keep the same comparison. Follow D08_S and pause at tick 50.

“Six starter drones crash between ticks 46 and 62. On the right, D08_S still has O025 on board at the relay hub. Its battery rises from 55.8 to 64.8 at tick 50. It continues with the same parcel and makes the urgent delivery at tick 63. Just before that, our Heavy delivers a 10.8-kilo critical package at tick 61.”

**Shot C — Cold Chain Surge, ticks 88–160.** Compare `before_blackout_fix_pub_03.json` with `final_pub_03.json`. Pause at tick 120.

“Metro Central loses power at tick 90. At tick 120 four drones in the older run are waiting there with less than 23 battery each. In the new run, the Heavy is fully charged at West Clinic. The planner considers how long a drone might wait for a powered pad. From ticks 90 through 160 the older build makes 28 deliveries and the new one makes 37. Several changes contributed to that difference.”

## 2:30–3:30 | Generalization

**Slide 4.** “The worst map contributes 30 percent of a set’s score. Frontier Relay improved by ten points. Across the four maps we completed ten fewer deliveries, but priority, freshness and deadlines all affect their value. Gale Corridor and Cold Chain Surge lost points, so the trade-off varies by map.”

**Slide 5.** “We compared both versions on the same generated maps. We used 28 development maps for experiments, then checked two groups of 28 reserved maps. No-fly-zone hits dropped from seven to zero across those two groups. The average score changed by less than one point. We have better evidence for safety than for a gain on unseen maps.”

## 3:30–4:00 | Limits and credit

**Slide 6.** “Heavy cargo remains difficult. On Frontier Relay we completed just six of the 34 orders above 7.5 kilos. We tried adding a Heavy at the expense of a Runner and a Scout, and the overall public score fell. Warning times also limit how far ahead we can plan. We used AI coding agents for implementation, tests and replay analysis.”

Add a brief, accurate description of the decisions your team made and checked.

## Before upload

- [ ] The recording is 3–5 minutes long and uses a human voice or written captions.
- [ ] The four final replays show 720.37, 686.83, 732.82 and 645.26.
- [ ] The submitted controller passes the checks in the [release guide](../README.md).
- [ ] The uploaded video opens in a private browser window without signing in.
