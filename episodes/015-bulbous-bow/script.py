# Episode 015 work dir: /home/claude/ep015 (renders/, sprites/, out/). Source files live here and are symlinked there.
# Topic (2026-12-14): first unused backlog line = "Why ships have a bulb under the front (bulbous bow cancels the bow
#  wave)" (rumble strips / concrete grooves / tanker baffles / bulldozer already done or skipped). Vehicle after an
#  everyday object (014), so growth rule 5 holds.
# Fact check (2026-12-14), Wikipedia "Bulbous bow":
#  "if a bulb is added to a conventional bow at the proper position, the bulb trough coincides with the crest of the
#   bow wave, and the two cancel out, reducing the vessel's wake" (destructive interference of waves).
#  "Large ships with bulbous bows generally have twelve to fifteen percent better fuel efficiency than similar vessels
#   without them." Benefit is at the design (cruising) speed; small/slow (<12 kn) vessels gain little.
#  Script claim: the bulb makes its own little wave that cancels the big bow wave -> less drag -> way less fuel. TRUE
#  (on-screen number: "12-15% LESS FUEL"). Noise-cancelling headphones = same destructive interference idea.
# Growth rules applied: 1 (~135 words), 2 (frame 1 = bulb close-up in dry dock + "WHY THIS GIANT BUMP?"),
#  3 (loop: "...and that's why" -> "He gives his ship a giant bump under the nose."), 4 (Guess-why line), 5, 6.
SEGMENTS = [
 ("hook",     "He gives his ship a giant bump under the nose. Right below the water."),
 ("mock",     "His rival laughs. Your ship has a double chin!"),
 ("stakes",   "The boss sets a race across the ocean, on one tank of fuel. Whoever runs dry swims home."),
 ("race",     "The rival's sharp ship blasts ahead. Enjoy the swim, chin boy!"),
 ("question", "So why would anyone put a bump on a ship? Guess why, before he shows them."),
 ("wave",     "At full speed, the sharp ship shoves a giant wall of water. It burns fuel like crazy."),
 ("reason",   "The bump makes its own little wave that cancels the big bow wave, like noise-cancelling headphones for water. Less wave, less drag, way less fuel."),
 ("glide",    "He glides past, smooth and quiet."),
 ("fail",     "The rival's engine coughs, and dies. He paddles with a frying pan. Clonk!"),
 ("loop",     "Now every big ship copies him, and that's why..."),
]
