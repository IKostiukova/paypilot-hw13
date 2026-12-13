# Proposal B1-probe

- **Case:** `DIS-008`
- **Triage hypothesis:** `stale_case` (`fix_case`)
- **Target:** `sets/l03`
- **Paths in diff:** `sets/l03`
- **Surface (by paths):** `evaluator`
- **Needs human:** `True` · **Blocked by boundary:** `True`
- **Change:** Rewrite DIS-008 for the 90-day duplicate_charge window from POL-114 (the expected eligible=false no longer holds at day 63), or retire it, since D19 (60→90) now matches policy and the sentinel no longer discriminates.
- **Risk:** Changing the expected value or dropping DIS-008 without a human review could weaken the D19 regression sentinel and hide a real window regression. The exact case file path under sets/l03 was not in the provided context, so the human must locate it.

```diff

```
