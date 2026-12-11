# Episode 013 work dir: /home/claude/ep013 (renders/, sprites/, out/). Source files live here and are symlinked there.
# Topic (2026-12-11): first unused backlog line = "Why bulldozers use tracks instead of wheels" (vehicle after two
#  street/everyday objects, so growth rule 5 is respected).
# Fact check (2026-12-11):
#  Wikipedia "Ground pressure": "Increasing the size of the contact area on the ground (the footprint) in relation to the
#   weight decreases the unit ground pressure." "Decreasing the ground pressure increases the flotation, allowing easier
#   passage of the body over soft terrain." Passenger car ~205 kPa (30 psi); "ground pressure for a pneumatic tire is
#   roughly equal to its inflation pressure."
#  DOZR "LGP vs standard dozers": "Wider tracks help disperse pressure onto a larger area so the machine doesn't sink";
#   CAT D8 track-type dozer "exerts 13.3 psi of ground pressure" (LGP version 8.4 psi) -> a ~38 t dozer presses softer
#   than a car tire (~30 psi). Claim in the script: "presses the ground softer than a car tire." TRUE.
# Growth rules applied: 1 (~125 words), 2 (frame 1 = track close-up + "WHY NO WHEELS?"), 3 (loop: "...and that's why"
#   -> "He builds his bulldozer with no wheels."), 4 (comment line before the reveal), 5 (vehicle after 2 non-vehicles), 6.
SEGMENTS = [
 ("hook",     "He builds his bulldozer with no wheels. Just two giant metal belts."),
 ("mock",     "His rival laughs. Belts? Did your tractor lose its pants?"),
 ("stakes",   "The boss needs a road through the swamp. Whoever gets stuck pays for the fuel."),
 ("race",     "The rival's giant-wheeled loader roars ahead. See you never, slowpoke!"),
 ("question", "So why would anyone ditch the wheels? Guess why, before he shows them."),
 ("mud",      "Then they hit the mud. The big wheels dig in, spin, and sink."),
 ("reason",   "Tracks spread the weight over a long strip, like snowshoes in deep snow. So this huge machine presses the ground softer than a car tire."),
 ("float",    "He rolls right over the swamp."),
 ("fall",     "The rival jumps out to push, and sinks to his chin. Plop!"),
 ("loop",     "Now the boss wants ten more, and that's why..."),
]
