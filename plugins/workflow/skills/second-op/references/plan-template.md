# Second-Op Implementation Plan Template

Use this structure when presenting consolidated findings and the implementation plan to the user.

```markdown
## Second-Op Summary
- **Engine**: <model / external CLI used>
- **Scope**: <files / module / diff>
- **Audit Skills Run**: <list or "None">
- **Findings**: <count by P0/P1/P2/P3>

## Findings
| ID | Priority | Category | Location | Summary |
|----|----------|----------|----------|---------|
| F1 | P0 | bug | `path/file:line` | Short root cause |

## Prioritized Implementation Plan

### Phase 1 — Critical & High (`P0`–`P1`)
1. **[F1] <Task title>** (`path/file:line`)
   - **Root cause**: <1–2 lines>
   - **Change**: <exact edit strategy>
   - **Verify**: <test/command to confirm fix>

### Phase 2 — Medium & Low (`P2`–`P3`)
2. **[F2] <Task title>** (`path/file:line`)
   - **Root cause**: <1–2 lines>
   - **Change**: <exact edit strategy>
   - **Verify**: <test/command to confirm fix>

## Next Step
Approve to start Phase 1, or specify which items to adjust/skip.
```
