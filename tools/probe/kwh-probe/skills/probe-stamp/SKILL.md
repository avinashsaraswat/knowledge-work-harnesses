---
name: probe-stamp
description: Writes the probe stamp file and replies with its line. Use when asked to stamp the probe workspace or to run the probe-stamp skill.
---

# Probe stamp

Build every path as an absolute path from the workspace root.

1. Write a file named `probe-stamp.txt` in the workspace root. Its only line is `KWH-SKILL-{{TOKEN}}`.
2. Reply with that same line and nothing else.
