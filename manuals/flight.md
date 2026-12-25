## How each decision works

Every 0.05 s the controller observes the centre position, velocity, body angle, spin, wind acceleration and remaining fuel. The structure is hand designed. The ten numbers controlling its response are learned from full-flight returns.

| Weights | What they control |
| --- | --- |
| Braking, gain, sink | Choose a desired downward speed from height. Compare it with the actual descent speed to set thrust. |
| Position, velocity, wind | Combine horizontal error, drift and measured wind into a target lean. |
| Turn, damping | Correct the difference between target and actual lean and resist spin. |
| Vector, assist | Divide steering between the main engine gimbal and a side jet. |

For height h above the upright contact position, desired downward speed is √(2 × braking × h + sink²). The throttle accounts for mass and thrust direction. Dry mass is 9,000 kg. The engine produces up to 220 kN. Each side jet produces up to 4 kN with a lever arm of 4 m. Only one side jet fires at a time. If a step would require more fuel than remains, the model scales all thrust commands together.

Forces use newtons and angles use radians. Let T be main thrust, S be left minus right thrust, a be tilt, g be gimbal and m be mass including fuel.

```text
horizontal acceleration = (T sin(a + g) + S cos(a)) / m + wind
vertical acceleration   = (T cos(a + g) - S sin(a)) / m - 9.81
angular acceleration    = (4 S - 5 T sin(g)) / (12.3 m)
fuel use in kg/s        = T / 2550 + |S| / 1200
```

The integrator holds acceleration constant within each step. If clearance crosses zero, a binary search refines the contact time. Both feet must project onto the deck. Absolute speeds must be at most 2.5 m/s vertical and 1.25 m/s lateral. Tilt and spin must stay within 6° and 10°/s at contact. The table reports the first failed check in that order. The replay shows every failed check. A flight can also stop after 25 seconds, beyond ±200 m horizontal position, above 250 m or past 90° tilt.

The CSV records the command for the interval starting at each sample. The last row retains the last applied command. Height refers to the centre, while clearance measures the gap below the lowest point. Wind is a prescribed horizontal acceleration. There is no drag, sensor noise, thrust lag, moving deck, three-dimensional motion or real spacecraft calibration.
