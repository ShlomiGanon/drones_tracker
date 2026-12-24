"""The parts of MMA-SORT and the rules for switching them."""

SYSTEMS = (     # code, text, can be switched, what happens when it is off
    ("DET", "Dual-YOLOX detector: finds UAV boxes in each frame", False, ""),
    ("OGAA", "Offset-Guided Adaptive Alignment: aligns RGB and IR feature maps", False, ""),
    ("ADFM", "Adaptive Dynamic Fusion Module: fuses raw and aligned features", False, ""),
    ("KF", "Kalman Filter: predicts where each track will be next", True, "the predicted box is the last observed box"),
    ("AREID", "Appearance Re-ID (ResNet18): tells similar UAVs apart", True, "no appearance cost anywhere"),
    ("MREID", "Motion cue from the Event camera, used in stage 3", True, "stage 3 does not use the Event camera"),
    ("A1", "Association stage 1: matches detections to active tracks", True, "skipped"),
    ("A2", "Association stage 2: re-links leftovers to lost tracks by appearance", True, "skipped"),
    ("A3", "Association stage 3: confirms new tracks", True, "new tracks are confirmed by box overlap only"),
    ("TB", "Long track buffer (240 frames); OFF = 30 frames", True, "the buffer is 30 frames"),
)
LOCKED = tuple(s[0] for s in SYSTEMS if not s[2])
SWITCHES = tuple(s[0] for s in SYSTEMS if s[2])


class Refused(Exception):
    """The request cannot run. The text is shown to the user."""


def resolve(wanted, has_event=True):
    """(systems that will be on, messages). Locked parts are always on."""
    wanted = {w.strip().upper() for w in wanted if w.strip()}
    unknown = wanted - set(SWITCHES) - set(LOCKED)
    if unknown:
        raise Refused(f"Unknown system: {', '.join(sorted(unknown))}. Possible: {', '.join(SWITCHES)}")
    on, notes = wanted & set(SWITCHES), []
    if "A2" in on and "AREID" not in on:
        on.discard("A2")
        notes.append("A2 is off as well, because it only compares appearance (AREID).")
    if "MREID" in on and not has_event:
        on.discard("MREID")
        notes.append("MREID is off, because there is no Event input.")
    if not on & {"A1", "A2"}:
        raise Refused("At least one of A1 and A2 must be on (A2 needs AREID). Without them no track can continue.")
    return tuple(s for s in SWITCHES if s in on), notes


def label(on):
    """Short text for a folder name."""
    off = [s for s in SWITCHES if s not in on]
    return "ALL" if not off else "no-" + "-".join(off)
