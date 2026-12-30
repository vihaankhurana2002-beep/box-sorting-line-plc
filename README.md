# Box-sorting line: PLC ladder program

A ladder program for a conveyor. It spots tall boxes, pushes them off to the side and lets short ones carry on. It counts both, raises an alarm on a jam, and stops safely.

![The ladder running in OpenPLC](OpenPLC_screenshots/3_ladder_running.jpg)

**Tools:** OpenPLC, ladder logic (IEC 61131-3), 40 rungs.

**Status:** all 8 tests and 5 extra checks passed in OpenPLC's simulator on 30 December 2026, with the real 1 s and 5 s timers. It has not run on a real PLC or conveyor.

## How it works
- **Start and Stop** use a seal-in rung. Stop and the emergency stop are normally closed, so a broken wire also stops the line.
- **Remembering boxes:** three memory slots hold the boxes between the entry and the pusher, in order. A tall-short-tall run works with all three on the belt.
- **Pusher:** runs for 1 second when a tall box arrives.
- **Jam alarm:** a box that is stuck at the entry, stuck at the pusher, or takes over 5 seconds between them.
- **Reset** only clears the fault. It can never start the line by itself.

![Flow diagram](Flow_diagram.png)

## Tests
| # | Test | Result |
|---|---|---|
| 1 | Start | Pass |
| 2 | Stop | Pass |
| 3 | Short box | Pass, no push |
| 4 | Tall box | Pass, one push |
| 5 | Tall, short, tall, all on the belt at once | Pass, boxes 1 and 3 pushed |
| 6 | Jam | Pass, alarm just after 5 s |
| 7 | Emergency stop during a push | Pass, motor and pusher off at once |
| 8 | Reset alone | Pass, the line stays stopped until Start |

The input timings are too quick to click by hand, so a small script switched the inputs through the debugger. The signals it recorded are in `source/openplc_web_log.json`. `source/run_tests.py` runs the same rungs outside OpenPLC as a second check.

## Limits
- At most 3 boxes between the entry and the pusher.
- Tall boxes need to be more than 1 s apart.
- Reset after a fault forgets the tracked boxes, so the belt must be cleared first.
- On a real machine the emergency stop must also cut power through a safety relay.

## Files
- `Ladder_diagram.pdf`: all 40 rungs with comments
- `IO_table_and_tests.xlsx`: inputs, outputs and the test table
- `OpenPLC_project/`: `BoxSortingLine.zip` opens in [OpenPLC's browser editor](https://edge.autonomylogic.com) with Import Project. `BoxSortingLine_SlowTest.zip` is the same ladder with slower timers, for clicking through by hand.
- `OpenPLC_screenshots/`, `Flow_diagram.png`, `Timing_tall_short_tall.png`
- `source/`: the scripts that built the ladder file and ran the checks
