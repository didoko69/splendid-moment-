# Episode 012 work dir: /home/claude/ep012 (renders/, sprites/, out/). Source files live here and are symlinked there.
# Topic choice (2026-12-10): the first unused backlog line ("concrete highways are grooved") is skipped because it is
#  visually the same as 009 ("Why Highways Have Grooves on the Edge"). Per growth rule 5 the biggest "wait, really?"
#  topic was picked instead: manhole covers.
# Fact check (2026-12-10):
#  Wikipedia "Manhole cover": "A round manhole cover cannot fall through its circular opening, whereas a square manhole
#   cover might fall in" ... "if it were inserted diagonally in the hole." Also: easier to roll, no need to align.
#  Live Science: "a round manhole cover, unlike a square one, will not fall back through its opening if rotated."
#   "A square cover, by contrast, could potentially fall through its opening if rotated diagonally."
#   "Each manhole opening contains a lip around its edge on which the cover sits."
# Growth rules applied: 1 (~140 words), 2 (frame 1 = round cover close-up + question), 3 (loop: "...a thousand more,
#   so..." -> "He makes his manhole cover perfectly round."), 4 (comment line before the reveal), 5 (street object after an
#   everyday object), 6 (title).
SEGMENTS = [
 ("hook",     "He makes his manhole cover perfectly round."),
 ("mock",     "His rival snorts. Round? What is that, a pizza?"),
 ("stakes",   "The boss picks one design for the whole city. The loser cleans the sewer."),
 ("tile",     "The rival's square lid fits like a tile. Yours looks like a cookie, loser!"),
 ("question", "So why would anyone make a lid round? Guess why, before he shows them."),
 ("truck",    "Test day. A garbage truck slams over both lids. They flip up and spin."),
 ("reason",   "The round lid lands flat on its lip. A circle is the same width every way you turn it, like a coin, so it can never slip through."),
 ("square",   "But a square hole is wider corner to corner. Tilt the square lid, and it slips right through. Clang!"),
 ("fall",     "The rival leans in to look, slips, and splash! Sewer duty starts early."),
 ("loop",     "Now the boss wants a thousand more, so..."),
]
