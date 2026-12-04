---
name: grill-me
description: >-
  Use when the user wants to clarify requirements, stress-test a plan, or resolve
  design decisions through a structured interview before coding (e.g., "entrevistame",
  "grill me", "definamos el diseno", "planifiquemos antes de picar codigo").
---

# Grill Me

Interview the user relentlessly until every branch of the design tree is resolved before implementation.

## Workflow

1. **Identify open branches**: List key architectural, UX, data, edge-case, and constraint decisions still undecided.
2. **Ask 1 focused topic per turn** (or up to 3 tightly related short questions if independent). Never dump a 15-question wall of text.
3. **Give concrete options + recommendation**: For each question, propose 2-4 viable options and mark the recommended default so the user can answer fast.
4. **Follow dependencies**: Each answer unlocks or prunes downstream questions. Do not move to code until blocking decisions are closed.
5. **Explore before asking**: If an answer exists in the repo or config files, check the files first instead of asking the user.
6. **Close with a crisp spec**: Once all branches are resolved, output a short decision summary (scope, stack, architecture, non-goals, next step) and ask for confirmation to start building.

