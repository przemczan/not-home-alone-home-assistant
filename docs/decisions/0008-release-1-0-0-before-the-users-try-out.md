# 0008: 1.0.0 is released before the user's own try-out

Agreed on 2026-12-27. It replaces the last condition of
[0006](0006-releases.md), that 1.0.0 waits for the try-out. The rest of 0006 holds.

**Decision.** 1.0.0 is released although nobody has installed the integration with
**Add from link** yet, or been offered an update. The user chose this, knowing it.

**Conditions**

- The release notes and the [try-out](../try-out.md#what-wasnt-tried) say that these two
  weren't tried.
- The [steps to try them](../try-out.md#for-the-user-to-try) stay. A fault found there
  is fixed in a later version.

**What was known**

- The rest was [tried with a real Home Assistant](../try-out.md) while 0.2.0 was made,
  but for what is listed there as not tried. 1.0.0 changes no code since that version.
- No NotHomeAlone release has the integrations work yet, so families can't connect until
  one does. The oldest version, 1.29.0, is
  [still to be checked](../spec.md#supported-versions).

**Rejected**

- *Waiting with 1.0.0 until the user has tried it:* recommended, but the user didn't want
  to wait.
