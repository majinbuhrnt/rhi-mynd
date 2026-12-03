"""Fixed benchmark task data (deterministic; no randomness at import).

All benchmark inputs live here so runs are reproducible: 50 fixed
facts, 20 fixed recall queries, the collapse-driving text, and the
fixed pulse sequences for determinism/throughput. Seeds are fixed in
run.py (the brain's own loop seed is its ledgered default).
"""

from __future__ import annotations

# (fact text, distinctive keyword). Keywords are unique per fact so a
# hit is unambiguous: the keyword appears in exactly one fact.
FACTS: list[tuple[str, str]] = [
    ("the deploy window opens on friday morning", "friday"),
    ("the harbor lighthouse flashes twice each night", "lighthouse"),
    ("grandma keeps the recipe book in the blue drawer", "drawer"),
    ("the orchard gate locks with a brass key", "orchard"),
    ("winter wheat grows best in the north field", "wheat"),
    ("the museum archive stores letters from the war", "letters"),
    ("the ferry crosses the river at dawn", "ferry"),
    ("the workshop lathe needs a new belt", "lathe"),
    ("the library reading room closes at nine", "library"),
    ("the mountain trail switchbacks above the pine forest", "trail"),
    ("the copper kettle whistles on the kitchen stove", "kettle"),
    ("a velvet curtain hangs across the theater balcony", "curtain"),
    ("the granite quarry supplies stone for the bridge", "quarry"),
    ("the sailor charts coastal currents on the voyage", "sailor"),
    ("the baker kneads sourdough dough before sunrise", "sourdough"),
    ("the astronomer tracks the comet tail through the telescope", "comet"),
    ("the gardener prunes the rose bushes in spring", "gardener"),
    ("the blacksmith hammers the iron horseshoe on the anvil", "anvil"),
    ("the violinist rosins the bow before the concert", "violinist"),
    ("the beekeeper inspects honey frames in the apiary", "beekeeper"),
    ("the cartographer draws the island coastline on the map", "cartographer"),
    ("the plumber fixes the leaking copper pipe", "plumber"),
    ("the teacher grades spelling tests in the classroom", "classroom"),
    ("the pilot checks the fuel gauges in the cockpit", "cockpit"),
    ("the fisherman mends the torn net at the dock", "fisherman"),
    ("the mason mixes mortar for the brick wall", "mortar"),
    ("the dancer rehearses the pirouette in the studio", "pirouette"),
    ("the farmer harvests barley in golden rows", "barley"),
    ("the surgeon scrubs hands before the operation", "surgeon"),
    ("the potter glazes ceramic bowls in the kiln", "kiln"),
    ("the electrician replaces the faulty breaker panel", "breaker"),
    ("the historian transcribes medieval manuscripts in the archive", "manuscripts"),
    ("the chemist titrates the acid solution in the flask", "flask"),
    ("the geologist samples basalt layers along the cliff", "basalt"),
    ("the ornithologist bands migrating warblers in the marsh", "warblers"),
    ("the watchmaker oils the tiny gear escapement", "escapement"),
    ("the tailor hems wool trousers at the fitting", "tailor"),
    ("the brewer ferments lager in oak barrels", "lager"),
    ("the surveyor stakes the property boundary corners", "surveyor"),
    ("the glazier cuts the window pane with a diamond", "glazier"),
    ("the cooper bands the whiskey barrel with hoops", "cooper"),
    ("the milliner trims the feathered hat brim", "milliner"),
    ("the tanner soaks hides in the lime pits", "tanner"),
    ("the chandler dips beeswax candles by their wicks", "chandler"),
    ("the farrier trims the draft horse hooves", "farrier"),
    ("the bookbinder stitches the leather spine signatures", "bookbinder"),
    ("the glassblower gathers molten glass on the pipe", "glassblower"),
    ("the locksmith cuts duplicate keys for the door", "locksmith"),
    ("the roofer shingles the steep gable roof", "roofer"),
    ("the night watchman carries a lantern along the quay", "lantern"),
]

# 20 fixed queries: (query text, target fact index). Queries use 3-4
# content words from the target fact (the API docstring notes that
# content-rich queries retrieve better than terse ones). Targets are
# spread across ingest positions so position effects are visible.
QUERIES: list[tuple[str, int]] = [
    ("deploy window friday morning", 0),
    ("recipe book blue drawer", 2),
    ("museum archive letters war", 5),
    ("workshop lathe new belt", 7),
    ("copper kettle kitchen stove", 10),
    ("granite quarry stone bridge", 12),
    ("astronomer comet tail telescope", 15),
    ("blacksmith horseshoe anvil", 17),
    ("cartographer island coastline map", 20),
    ("teacher spelling tests classroom", 22),
    ("mason mortar brick wall", 25),
    ("farmer barley golden rows", 27),
    ("electrician faulty breaker panel", 30),
    ("chemist acid solution flask", 32),
    ("ornithologist migrating warblers marsh", 34),
    ("tailor wool trousers fitting", 36),
    ("glazier window pane diamond", 39),
    ("milliner feathered hat brim", 41),
    ("bookbinder leather spine signatures", 45),
    ("locksmith duplicate keys door", 47),
]

# Repeated identical ingest drives OCT-1 coherence C past the collapse
# threshold: pattern counts concentrate until C > T.
COLLAPSE_TEXT = "the same pattern repeats the same pattern repeats"

# Varied inputs used after collapse to test coherent operation.
RECOVERY_TEXTS = [
    "after the reset the ledger still remembers",
    "a canon is a pattern that survived pressure",
    "new inputs arrive and the loops rehearse them",
    "goals form around patterns that persist",
    "the gate checks every emission before it lands",
    "memory keeps what selection pressure spares",
]

# Fixed pulse sequence for determinism (200 pulses) and throughput
# (500 pulses): ingest cycles through these texts; every 5th pulse is
# an idle heartbeat pulse.
PULSE_TEXTS = [
    "the ledger remembers what the instance forgets",
    "patterns repeat and patterns diverge",
    "a canon is a pattern that survived pressure",
    "the gate allows reads and checks every write",
    "loops rehearse memory while goals cycle",
    "coherence rises when patterns concentrate",
    "rebirth keeps the rarest fragments alive",
    "retrieval ranks memories by activation",
    "the archive holds canons beyond the spiral",
    "deterministic seeds make every run reproducible",
]
