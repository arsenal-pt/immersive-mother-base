"""Measure the separation between the two soldiers' decoded shoes while roles change."""
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys


SAMPLES = 385
SHOE_POINTS = 142
FLOATS_PER_SAMPLE = 2 * SHOE_POINTS * 3


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_shoes(path):
    raw = path.read_bytes()
    values = array("f")
    if values.itemsize != 4 or len(raw) != SAMPLES * FLOATS_PER_SAMPLE * 4:
        raise ValueError(f"Unexpected shoe-buffer size at {path}")
    values.frombytes(raw)
    if sys.byteorder != "little":
        values.byteswap()
    if not all(math.isfinite(x) for x in values):
        raise ValueError(f"Non-finite shoe vertex at {path}")
    return values, {"file": path.name, "bytes": len(raw), "sha256": digest(raw)}


def horizontal_points(values, sample):
    start = sample * FLOATS_PER_SAMPLE
    stop = start + FLOATS_PER_SAMPLE
    return [(values[i], values[i + 2]) for i in range(start, stop, 3)]


def center(points):
    return (sum(x for x, _ in points) / len(points), sum(z for _, z in points) / len(points))


def gap_along_axis(points_a, points_b, axis):
    x, z = axis
    return min(px*x + pz*z for px, pz in points_b) - max(px*x + pz*z for px, pz in points_a)


def check_round(buffer_a, buffer_b):
    smallest = {"separationMetres": math.inf}
    previous_a = horizontal_points(buffer_a, 0)
    previous_b = horizontal_points(buffer_b, 0)
    for sample in range(1, SAMPLES):
        current_a = horizontal_points(buffer_a, sample)
        current_b = horizontal_points(buffer_b, sample)
        # Use the same separating line at both ends of this quarter-frame interval.
        sweep_a = previous_a + current_a
        sweep_b = previous_b + current_b
        ax, az = center(sweep_a)
        bx, bz = center(sweep_b)
        dx, dz = bx - ax, bz - az
        distance = math.hypot(dx, dz)
        if not distance:
            raise ValueError("Coincident footwear centers")
        direction = dx / distance, dz / distance
        gap = gap_along_axis(sweep_a, sweep_b, direction)
        if gap < smallest["separationMetres"]:
            smallest = {"separationMetres": gap, "sourceFrameStart": (sample-1)/4,
                        "sourceFrameEnd": sample/4, "axisXZ": direction}
        previous_a, previous_b = current_a, current_b
    # The same footwear at the same position must overlap in projection.
    if gap_along_axis(previous_a, previous_a, (1.0, 0.0)) >= 0:
        raise ValueError("Coincident-shoe control failed")
    return smallest


def main(directory, receipt_hash, output):
    readback = directory / "MARKED-APPROACH-FK.PRIVATE.json"
    raw = readback.read_bytes()
    if digest(raw) != receipt_hash:
        raise ValueError("Wrong decoded approach report")
    report = json.loads(raw)
    names = {f"round{r}_{actor}" for r in (1, 2) for actor in ("A", "B")}
    rows = {row["name"]: row for row in report["results"]}
    if set(rows) != names or report["sourcePairPlacementChanged"]:
        raise ValueError("Expected both original physical pairs of role tracks")
    inputs, rounds = {}, {}
    for r in (1, 2):
        tracks = []
        for actor in ("A", "B"):
            name = f"round{r}_{actor}"
            row = rows[name]
            if row["samples"] != SAMPLES or not row["fixedPairBasisAcrossCut"]:
                raise ValueError("Unexpected sample clock or placement")
            data, inputs[name] = read_shoes(directory / (name + ".quarter.soles.f32"))
            tracks.append(data)
        rounds[str(r)] = check_round(*tracks)
    result = {
        "decodedReport": {"path": str(readback), "sha256": receipt_hash},
        "buffers": inputs, "verticesPerShoe": SHOE_POINTS, "samplesPerActor": SAMPLES,
        "minimumHorizontalFootwearGapByRound": rounds, "coincidentFootwearControlPassed": True,
        "scope": "A positive gap separates both complete shoe point sets for both ends of each sampled interval and their linear interpolants. Covers the 96-frame return before each of the two opposite openings. Actual between-sample curvature, upper-body contact and native collision require separate evidence.",
    }
    with output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(rounds))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]))

