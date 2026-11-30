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

## What counts as a fit

Let **key** be one realized section and **opening** the available space in one socket section. A planar fit exists if some rotation and one translation of the *whole* key put it inside the opening. Touching is allowed. A socket can have its own wall-angle errors, inward or outward wall offsets, and local corner restrictions. Positive socket-wall offset narrows the opening. An unspecified socket has an unresolved fit. A nominal 7 mm socket is an explicitly selected example.

For a candidate rotation, take the furthest extent of the turned key toward each socket wall. Subtract it from that wall's limit. The remaining half-planes describe exactly where the key center can go. A point in their intersection witnesses a fit at this angle. An empty intersection rules out this angle. A rounded segment can reach furthest **between** its endpoints, so the calculation checks the interior maximum of its quadratic wall projection too.

The executable accepts six independently specified socket walls plus extra half-planes, such as the corner stop in the drawing. With a curved or partly measured opening, a verified inner profile can witness a fit and a verified outer profile can rule out a pose. If all that is known is that the socket is marked “7 mm,” its actual profile remains unspecified. Where errors are bounded, a possible fit needs one admissible key/socket pair that fits. A guarantee requires a fitting pose for every admissible pair.

Depth can later index the opening as **opening(z)**. Even in a straight insertion with fixed orientation and a uniform shank, the same pose must work through all engaged sections. A fit at the mouth establishes only the planar result there. No measurements of this particular key or socket have been supplied.

## Types and execution

The pure Idriç example takes a list of grinder passes and a local rounding choice, and returns a section with positive area if any usable cross-section survives. Each pass identifies the face, angular error and signed excess cut. The fit operation takes this section, an in-plane turn, and an independently supplied convex socket section. It returns a translation witness, an obstruction at the supplied angle, missing socket geometry, or a degenerate key. Only the example driver performs I/O.

The geometry uses the same exact rational library and host compiler as the welded-frame example. A point is stored as **(x, √3 y)** for Cartesian millimetres (x, y). This makes all six ideal flats and their intersections exact. A face-angle parameter is tan(ε)/√3. A general trial rotation is specified by tan(angle/2)/√3 or by the half-turn. Rational inputs select exact members of these geometric families. Wall inequalities have outward orientation and are invariant under positive rescaling. A local trim fraction from 0 through 1/2 along each incident edge keeps neighboring blends from crossing.

The model and the executable checks are in [AllenKey.idric](AllenKey.idric) and [Main.idric](Main.idric). Build `intervals-idric.ipkg` with the pinned compiler and Chez runtime. Set `IDRIS2_PATH` to the absolute path of the interval checkout's `build/ttc` directory. Give `idris2 --build` the absolute path of this example's `ground-allen-key.ipkg`, then run `build/exec/ground-allen-key` inside the example directory. [Idriç compiler revision](https://github.com/isomorphisms/Idric/tree/2bce7677f513d711875e978bd6f5ad28b9e54d58) · [Exact interval revision](https://github.com/dilapidated-shed/intervals.idr/tree/b3574ac06101f53a97c10839b420e656bd93bf46) · [Welded-frame example](https://github.com/bl4ckb4ll/econometrician/blob/aea83f57a8c764ba3f1f637faf0c3ed00e886ab1/examples/autogenerated/welded-frame-gap-order/attempt.md)

All 18 synthetic geometry checks passed on x86-64 Debian with Chez 10.4.1. Five independently rebuilt changes each failed a check when they discarded grinding depth, used only arc endpoints, forced the key to be centered, assumed fit in an unknown socket, or ignored later grinder contacts. These checks use the Idriç implementation directly.
