# Edit .qxw files as text; never re-save through QLC+

The repaired show is written by editing the text of only the Show's tracks and timeline items, plus one added Audio function. Every other byte of the user's file is copied unchanged, and the file is never loaded and re-saved through QLC+ or a general XML serialiser. Spike 2 showed that a QLC+ re-save silently dropped the DMX output patch, made audio paths absolute and rewrote the Virtual Console XML. Users would lose working setup they never asked us to touch.

## Considered Options

- **Parse and re-serialise the whole file with an XML library**: simpler code. Rejected because it reorders attributes and rewrites whitespace, entities and the DOCTYPE, so diffs stop being reviewable and QLC+-specific quirks are at risk.
- **Drive QLC+ to do the save**: guarantees a file QLC+ accepts. Rejected because of the side effects above.

## Consequences

- The writer depends on QLC+ keeping its timeline XML layout. It has been identical from 4.14.3 to 5.3.1, so tests must cover each supported version.
- QLC+ silently drops timeline items that reference missing functions, so the tool must check references itself before writing.
