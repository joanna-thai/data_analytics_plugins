---
description: Adapt the data-analytics toolkit to this project — detect the stack and write DATA_CONTEXT.md
argument-hint: "[optional notes: industry, warehouse, BI tool]"
---

Set up this project for data work using the `data-project-context` skill.

User notes (may be empty): $ARGUMENTS

1. Run the stack detector from the skill (`scripts/detect_stack.py --root .`).
2. Read any existing `DATA_CONTEXT.md`, `README`, dbt project and docs folder.
3. Ask me at most 5 questions for what detection could not answer (warehouse/dialect,
   industry + key metrics with definitions, BI destination, Python flavour,
   sensitive-data rules). Use the industry profiles reference to propose defaults.
4. Write/update `DATA_CONTEXT.md` from the template (preserve human-written sections).
5. Recommend next steps: `/connect-warehouse` if no connection is configured, and
   which skills/agents fit this stack. Show a 5-line summary of what was recorded.
