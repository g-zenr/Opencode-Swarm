---
name: ui-design-system
description: Use before designing, building or reviewing any user interface. Takes in the existing codebase's visual language, records it in a DESIGN.md at the project root, and applies UI/UX principles so every screen stays consistent and avoids generic generated styling.
---

# Design from one written system

Every UI change follows one `DESIGN.md` at the project root. Write it or update it
before writing UI code. Never invent a colour, size, radius, shadow or component
variant that the file does not define. When the file is missing a decision,
decide once, add it to the file, then use it.

## 1. Intake: find out what already exists

Never assume a blank project. Run the intake from the project root before the
first UI task, and again when `DESIGN.md` is older than the styling it describes:

```sh
python .opencode/skills/ui-design-system/scripts/design_intake.py --root . --markdown
```

Use the actual skill location if it is installed globally. The script only reads
files. It reports the frameworks, token sources, values in use and drift. Then
follow [the intake procedure](references/intake.md) to sort the project into one
of three cases:

- **Established**: tokens and components exist and are mostly followed. Record
  them as they are. Your job is to follow them, not to restyle them.
- **Drifting**: a system exists but files bypass it with one-off values. Record
  the intended system, list the drift and fix it only where the task touches it.
- **Greenfield**: there is no system. Choose a visual direction with the user
  (see the template's direction section) before building screens.

Read two existing screens and the shared components before you decide. The scan
only counts values. Their meaning comes from reading how they are used.

## 2. Write or reconcile DESIGN.md

Copy [the template](references/design-md-template.md) to `DESIGN.md` when none
exists. Fill each section from intake evidence and cite the source file for
existing tokens. Mark unknowns `TBD` rather than guessing. When a file already
exists, update only the sections the task affects and keep the user's decisions.
A change to an existing token is a design decision: ask the user before you
change it, and record the reason in the decision log.

## 3. Design the screen

Apply [the principles](references/principles.md) in this order:

1. **Purpose.** Name the user, their task and the one primary action on the screen.
2. **Structure.** Arrange content by priority. Group related items and leave
   unrelated ones apart. Disclose advanced options progressively.
3. **System.** Build only from the `DESIGN.md` tokens and existing components.
   Reuse before you add. A new component needs a named reason and a file entry.
4. **States.** Design empty, loading, partial, error, denied and success states,
   and the overflow cases for long text, many items and narrow screens.
5. **Access.** Meet WCAG 2.2 AA: contrast, focus, keyboard order, target size,
   labels, reduced motion and zoom to 200%.
6. **Words.** Use the product's vocabulary, specific verb labels and plain errors
   that say what happened and what to do next.

Avoid the generic generated look listed under "Visual tells" in the principles:
gradient heroes, three identical cards, everything centred, emoji icons, glow and
glass effects, default font stacks used without a decision, and filler copy.

## 4. Review against the system

Check the result with [the review rubric](references/review.md) at a narrow and
a wide viewport. Every value in the diff must trace to a `DESIGN.md` token or a
recorded exception. Run the intake again and compare its drift with the baseline:
the change must not add new one-off values.

## Evidence

Report the intake case (established, drifting or greenfield) and the scan command
used, the `DESIGN.md` sections created or changed, any new token or component with
its reason, and the rubric result per section with viewport sizes and screenshot
paths. List untraced values and unresolved `TBD` decisions. Mark the review
PARTIAL when screens were not rendered in a browser.
