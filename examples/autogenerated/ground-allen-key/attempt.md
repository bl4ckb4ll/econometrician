# Grinding an 8 mm Allen key to fit a 7 mm socket

Look straight down the key. The 8 mm and 7 mm dimensions run between opposite flats. On centered, regular hexagons the faces lie 4 mm and 3.5 mm from the center. The nominal cut takes **0.5 mm off each face**.

![The 8 mm stock surrounds the 7 mm key. A close-up shows a local socket wall touching a rounded corner where the sharp corner would interfere.](profiles.svg)

Both corner profiles in the close-up give the same three across-flats readings. The difference shows up when that particular corner reaches the socket wall.

## What the hand can change

Take the midpoint of one intended flat as the reference. Let *along* measure millimetres along the flat and *out* measure millimetres from the key center along its outward normal. One steady pass retains the metal satisfying

```text
out ≤ 3.5 mm − excess_depth − along × tan(ε).
```

Each flat has its own signed angle ε and excess depth. Positive depth takes more metal. With ε = 0, taking an extra 0.10 mm from just one side leaves that pair 6.90 mm across. The other two pairs can still read 7.00 mm. With depth correct, a 1° tilt about the midpoint changes the cut by about 0.035 mm in opposite directions at the two ends of the intended flat. Its half-length is 7/(2√3) mm.

Two steady passes still meet in a sharp point. If the two adjacent faces are numbered counterclockwise, the interior angle becomes 120° + εᵢ − εᵢ₊₁. A shared tilt cancels from this angle. As the hand rolls across the meet **while the wheel is cutting**, intermediate orientations can take the tip off. Rocking during one face pass can also leave a crown in the middle of that face. At contact time *t*, use the setup angle εᵢ plus the hand's movement ωᵢ(t), paired with the depth at that instant. The retained section is the intersection of the original stock with every cut. Repeating a pass cannot put metal back.

Where a smooth transition is wanted, trim back from an actual intersection along its two surviving edges and join the trim points with a quadratic Bézier whose control point is the old intersection. The curve is tangent to both flats and lies inside the old corner. Each tangent along the curve describes a possible wheel angle and infeed during the roll. Zero trim preserves the sharp meet. The trim may differ at every meet, including a ridge formed by rocking on a single face. The corner shape needs its own measurement or assumption. The pass history, depths and rounding may share a hand-motion source.

## Where the errors meet

![Opposite flats with the same final width and different midlines, followed by a corner plunge that shortens its two flats unequally.](contact-connections.svg)

**One face and its opposite.** Start with the two opposite faces 8 mm apart. Suppose a particular setup removes 0.10 mm per second of engagement on either face. This rate is synthetic. The same ten seconds can produce either of these sections.

| Right / left time | Right / left removal | Final width | Pair midpoint relative to stock |
| --- | --- | --- | --- |
| 5 s / 5 s | 0.50 / 0.50 mm | 7.00 mm | Centered |
| 6 s / 4 s | 0.60 / 0.40 mm | 7.00 mm | 0.10 mm left |

With parallel flats the sum of the two removals sets width. Half their signed difference sets the midpoint. The table transfers one second from one side to the other. Simply adding a second on the right would also narrow the key. Different removal rates on the two faces can change the width even when the total time is fixed.

Tilt makes the pair a function of *where* you look. Pick a tangent direction on the right flat and measure both faces at the same physical station *s* along it. Let *d* stand for excess inward depth at each face midpoint and *k* for the tangent of its signed angular error. Positive angle means counterclockwise on both sides. In millimetres along the rightward nominal normal,

```text
gap(s)      = 7 − (d_right + d_left) + (k_left − k_right) × s
midpoint(s) = (d_left − d_right)/2 − (k_right + k_left) × s/2.
```

Equal tilts keep the faces parallel and move the pair midpoint as you traverse it. Opposed tilts can keep the midpoint fixed while one end opens and the other narrows. These are distances between working face lines at a common station wherever both faces survive. A caliper instead spans the extremal material in its jaw direction.

**One pair and the other two.** Leave the other four faces nominal in the 6 s / 4 s example. All three across-flats widths are exactly 7 mm. To enter an ideal aligned socket, the displaced pair requires a shift 0.10 mm right. The other two pairs together require zero shift. All six walls must accept the same key position, so the aligned fit fails. For untilted faces, projections of a common center must obey midpoint(East) + midpoint(NorthWest) = midpoint(NorthEast), since their unit normals obey the same relation. If the entire hexagon is displaced coherently, a single translation restores the fit. With just an extra inward cut and no protrusion, the old fitting pose remains available.

**The two ends of one flat.** Suppose the wheel line passes through the intended depth at a contact station *p*. At any station *s*, the signed excess inward reach of that line is

```text
reach(s) = depth_at_press_point + (s − p) × tan(angle).
```

If you hold one end fixed and tilt, the entire length of the flat is the lever arm at the far end. At 1° the far end of a nominal 7 mm key's flat moves about 0.071 mm from its intended line. Holding the midpoint fixed halves that end error and reverses its sign at the other end.

Coming up to an existing flat at a tilt puts the first contact at the proud end. As the wheel advances at that same angle, the boundary between the new and old flats walks toward the far end. For a synthetic slope tan(ε)/√3 = 1/100 (about 0.99°), 0.035 mm of advance from first touch along the nominal face normal brings the cut to the midpoint. The other half of the old flat survives. At 0.070 mm the cut reaches its far endpoint. At a fixed tilt ε, an extra wheel-normal plunge moves that boundary along the old flat by plunge/|sin ε| until the face runs out. At 1°, another 0.01 mm of penetration uses up about 0.57 mm of flat. A single angle can therefore leave a little bevel, half a flat, or an entirely new flat, depending on the advance during contact.

Where the hand pushes can differ from where the wheel touches. A normal force applied a signed distance along the face from a support has a turning moment proportional to that distance. Moving the same force across the support reverses that moment. Inferring the resulting wheel angle requires the grip and support response. Here the contact angle is an input, and *p* registers a point on the wheel line.

A late release can perturb several quantities at once. At a fixed target station, the first-order change of reach during an extra instant δt is

```text
[depth_rate + (s − p) × sec²(angle) × angle_rate − press_point_speed × tan(angle)] × δt.
```

Angle rate here is in radians per second. Each term uses the **same** δt. In one synthetic example a one-second delay moves the midpoint cut 0.020 mm inward and tips the wheel by about 1°. The new line reaches 0.055 mm past nominal at one end and falls 0.015 mm short at the other. If an earlier pass already reached nominal there, the shorter reach leaves that metal surface where it was. The cut depends on which wheel lines actually touch the surviving material.

**Two flats sharing a corner.** Changing one face moves its junction with each neighbor. Deepening the right flat by 0.10 mm with the neighboring angles correct actually lengthens the right flat and shortens both neighbors. Tilting the right flat around its midpoint instead sends its two meets in opposite radial directions. The interior angle at each meet depends on the difference of its two face errors. With all six errors equal, all six corners remain 120°. Under the midpoint-pivot convention the regular section rotates and its true across-flats width becomes 7 cos(ε) mm, as long as the stock leaves all six ground meets intact.

Holding the wheel on the corner at one intermediate angle gives a bevel. Let *h* be its additional penetration from the old corner along the **wheel normal**. If that normal is θ from the first outward face normal and γ − θ from the second, the two flats lose lengths *h*/sin θ and *h*/sin(γ − θ) along their surfaces. Walking a distance along either flat projects that distance times the sine of its angle onto the wheel normal. These lengths apply while both endpoints still fall on their flats. At a regular corner γ = 60°. With *h* = 0.10 mm a 30°/30° split takes 0.20 mm from each. A 20°/40° split takes 0.292 mm from the first and 0.156 mm from the second.

Extra dwell at a held angle can deepen that same bevel. During a roll, the time and load at each *engaged* angle determine where the next cut begins and how far it advances. A pause partway through can leave a facet in an otherwise rounded transition. The executable replays held contacts in order against the current surface. It accepts a witnessed advance or a rate specified for that contact under its recorded conditions. With only time and pressure it returns the unresolved episode and the last known section. A wheel touching only a small patch can hollow a flat locally. That case requires a footprint and a local removal law and is also reported as unresolved. [General ε-structures](../../../notes/general-epsilon-structures.md)

## What counts as a fit

Let **key** be one realized section and **opening** the available space in one socket section. A planar fit exists if some rotation and one translation of the *whole* key put it inside the opening. Touching is allowed. A socket can have its own wall-angle errors, inward or outward wall offsets, and local corner restrictions. Positive socket-wall offset narrows the opening. An unspecified socket has an unresolved fit. A nominal 7 mm socket is an explicitly selected example.

For a candidate rotation, take the furthest extent of the turned key toward each socket wall. Subtract it from that wall's limit. The remaining half-planes describe exactly where the key center can go. A point in their intersection witnesses a fit at this angle. An empty intersection rules out this angle. A rounded segment can reach furthest **between** its endpoints, so the calculation checks the interior maximum of its quadratic wall projection too.

The executable accepts six independently specified socket walls plus extra half-planes, such as the corner stop in the drawing. With a curved or partly measured opening, a verified inner profile can witness a fit and a verified outer profile can rule out a pose. If all that is known is that the socket is marked “7 mm,” its actual profile remains unspecified. Where errors are bounded, a possible fit needs one admissible key/socket pair that fits. A guarantee requires a fitting pose for every admissible pair.

Depth can later index the opening as **opening(z)**. Even in a straight insertion with fixed orientation and a uniform shank, the same pose must work through all engaged sections. A fit at the mouth establishes only the planar result there. No measurements of this particular key or socket have been supplied.

## Types and execution

The pure Idriç example takes a list of grinder passes and a local rounding choice, and returns a section with positive area if any usable cross-section survives. Each pass identifies the face, angular error and signed excess cut. The fit operation takes this section, an in-plane turn, and an independently supplied convex socket section. It returns a translation witness, an obstruction at the supplied angle, missing socket geometry, or a degenerate key. Only the example driver performs I/O.

The geometry uses the same exact rational library and host compiler as the welded-frame example. A point is stored as **(x, √3 y)** for Cartesian millimetres (x, y). This makes all six ideal flats and their intersections exact. A face-angle parameter is tan(ε)/√3. A general trial rotation is specified by tan(angle/2)/√3 or by the half-turn. Rational inputs select exact members of these geometric families. Wall inequalities have outward orientation and are invariant under positive rescaling. A local trim fraction from 0 through 1/2 along each incident edge keeps neighboring blends from crossing.

The original absolute cuts, a cut registered at a press point, and a moving wheel line sampled at a shared timing offset are in [AllenKey.idric](AllenKey.idric). Opposite-pair gaps, midpoints, center consistency and surviving neighboring-face intersections are in [Connections.idric](Connections.idric). Ordered dwell starts from a convex polygon. Its advance is measured along the nominated face axis, so at a tilted hold its equivalent wheel-normal plunge is that advance times cos(ε). A finite set of held angles produces facets. An optional smooth blend describes an additional shape assumption. [ContactHistory.idric](ContactHistory.idric)

Build `intervals-idric.ipkg` with the pinned compiler and Chez runtime. Set `IDRIS2_PATH` to the absolute path of the interval checkout's `build/ttc` directory. Give `idris2 --build` the absolute path of this example's `ground-allen-key.ipkg`, then run `build/exec/ground-allen-key` inside the example directory. [Executable checks](Main.idric) · [Idriç compiler revision](https://github.com/isomorphisms/Idric/tree/2bce7677f513d711875e978bd6f5ad28b9e54d58) · [Exact interval revision](https://github.com/dilapidated-shed/intervals.idr/tree/b3574ac06101f53a97c10839b420e656bd93bf46) · [Welded-frame example](https://github.com/bl4ckb4ll/econometrician/blob/aea83f57a8c764ba3f1f637faf0c3ed00e886ab1/examples/autogenerated/welded-frame-gap-order/attempt.md)

All 47 synthetic checks passed on x86-64 Debian with Chez 10.4.1. Rebuilt copies with a reversed pivot sign, an angle frozen during a timed turn, a reversed opposite-face slope sign, a collapsed face counted as an active neighbor, or a dwell measured from the target instead of the remaining material each failed the corresponding check. [Pair and meet checks](ConnectionChecks.idric) · [Dwell and contact checks](ContactChecks.idric)
