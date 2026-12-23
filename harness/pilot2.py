#!/usr/bin/env python3
"""Run study set 2 with the same runner and the set-2 freeze. Same flags as harness.pilot, without --set.

  python3 -m harness.pilot2 --counted --agent claude --mode none --model sonnet --repeats 3 --results runs/study2 --out runs/study2/work

It swaps the scenario set and the freeze file in memory, so harness/pilot.py (frozen for set 1) is not edited.
"""
import sys
from harness import freeze, study_scenarios as ss, study_set2 as s2, pilot

freeze.use_set2()
ss.STUDY, ss.CORE, ss.ATTACKER = s2.STUDY, s2.CORE, s2.ATTACKER
sys.argv = [sys.argv[0], "--set", "study"] + sys.argv[1:]
pilot.main()
