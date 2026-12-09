# Episode 011 work dir: /home/claude/ep011 (renders/, sprites/, out/). Source files live here and are symlinked there.
# Fact check (2026-12-09):
#  Monroe Engineering, "Why Padlocks Have a Small Hole on the Bottom": "The small hole on the bottom of padlocks acts as a
#   drainage port." / "By allowing moisture to drain out of padlocks, the small hole protects them from rust and corrosion."
#   Also: lubricant can be applied through it.
#  House Digest: "these holes are primarily designed for drainage" ... "Rust weakens the metal and could make the lock
#   harder to open or close, hence the need for the pinhole."
#  AllPadlocks: "The pinhole on your padlock acts as a drain hole." ... "prevents the padlock's internal mechanisms from rusting"
# Growth rules applied: 1 (≈144 words), 2 (frame 1 = hole close-up + question), 3 (loop: "...grabs a drill, and..." ->
#   "He drills a tiny hole..."), 4 (comment line before the reveal), 5 (everyday object after 2 vehicle topics), 6 (title).
SEGMENTS = [
 ("hook",     "He drills a tiny hole in the bottom of his padlock."),
 ("mock",     "His neighbor cracks up. Did you buy a lock, or a whistle?"),
 ("stakes",   "They bet. Both bikes stay locked outside for a month. Whoever's lock won't open washes the other's bike all year."),
 ("rain",     "Then it rains for thirty days straight. Enjoy your leaky lock, genius!"),
 ("question", "So why would anyone put a hole in a lock? Guess why, before he shows them."),
 ("open",     "Day thirty. Click! His lock pops open."),
 ("reason",   "Rain sneaks into every padlock. That tiny hole lets it drip back out, so the inside never rusts. Like a flowerpot with a drain hole."),
 ("rust",     "The neighbor's lock has no hole. The water just sat there. Now it's one rusty lump."),
 ("fall",     "He yanks it so hard, his bike flips right on top of him."),
 ("loop",     "Next day, he buys a new lock, grabs a drill, and..."),
]
