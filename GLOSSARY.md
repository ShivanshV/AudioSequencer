# AudioSequencer

Repairs a lighting show's cue timeline after the music it was programmed to is re-edited.

## Language

### Inputs and output

**Show**:
A lighting timeline of **Cues** programmed to music played by its **Audio Cues**.
_Avoid_: sequence, project, workspace

**Cue**:
One timed lighting item on a **Show**'s timeline, with a start and a duration.
_Avoid_: item, event, ShowFunction, lighting cue

**Audio Cue**:
A timed item on a **Show**'s timeline that plays music.
_Avoid_: audio item, track

**Old Mix**:
The music the **Show** was originally programmed to: its **Audio Cues** in timeline order, with silence between them.
_Avoid_: original audio, source track

**New Mix**:
A re-edit of the **Old Mix**: sections may be cut, moved, repeated, sped up, or new music added.
_Avoid_: target audio, new track

**Repair**:
Producing a new **Show** that follows the **New Mix**, from the original **Show**, the **Old Mix** and the **New Mix**. The original is never changed.
_Avoid_: retime, conform, resync

### Matching

**Music Map**:
The correspondence from **Old Mix** time to **New Mix** time.
_Avoid_: alignment, time map, warp

**Edit Point**:
A place in the **New Mix** where the music stops continuing from the same place in the **Old Mix**: a cut, a jump, or the start or end of a **Gap**.
_Avoid_: splice, seam

**Gap**:
A stretch of the **New Mix** with no counterpart in the **Old Mix**.
_Avoid_: insert, new section

### Cue outcomes

**Moved**:
A **Cue** whose music was found in the **New Mix** with confidence, so it is placed at its new time.

**Cut**:
A **Cue** whose music is entirely absent from the **New Mix**.
_Avoid_: deleted, dropped

**Flagged**:
A **Cue** given a proposed new time that needs the user's review, always with a reason (crosses or sits near an edit point, ambiguous repeat, low confidence).
_Avoid_: near-edit, uncertain, warning

**Flagged Track**:
The single muted track in a repaired **Show** that holds every **Flagged** cue at its proposed time, for the user to check and then unmute.
_Avoid_: review track, FLAGGED track

### What the user gets

**Report**:
The HTML file saved beside a repaired **Show** that explains its **Repair**: the **Music Map**, every **Cue**'s outcome, the **Gaps** and any warnings.
_Avoid_: summary, log, results page
