# Intake: reading an existing codebase's design

Most projects already have a visual language, even if nobody wrote it down. The
intake finds it, records it in `DESIGN.md`, and separates the intended system from
accidental drift. It reads files and never changes them.

## Step 1. Run the scan

```sh
python .opencode/skills/ui-design-system/scripts/design_intake.py --root . --markdown
```

Add `--json` instead of `--markdown` to save a machine-readable baseline, for
example to `swarm-runs/design-intake.json`, and compare it after the change.
The scan reports:

- **Stack:** UI frameworks and styling systems found in package manifests
  (Tailwind, CSS modules, Sass, styled-components, Emotion, MUI, Chakra, Ant
  Design, Bootstrap, shadcn/ui, Radix, Vuetify and others).
- **Token sources:** files that look like the source of truth, such as Tailwind
  config, CSS custom property files, theme files and design token JSON.
- **Defined tokens:** CSS custom properties with their values.
- **Values in use:** colours, font families, font sizes, spacing, radii, shadows,
  breakpoints and z-index values, with counts and example locations.
- **Drift signals:** near-duplicate colours, raw values beside defined tokens,
  Tailwind arbitrary values such as `p-[13px]`, and categories with too many
  distinct values.
- **Component folders:** likely shared component directories.

The numbers are heuristics. A colour used 200 times may be a legacy leftover and a
colour used twice may be the brand accent. Read the code before deciding.

## Step 2. Read the real interface

1. Open the token source and the theme. Note naming (for example `--color-primary`
   versus `brand-600`) and whether a dark theme exists.
2. Read the shared component folder. List the components, their variants and
   which ones are actually imported by pages.
3. Read two or three representative screens: one form, one list or table, one
   detail or dashboard. Note layout, spacing, type and how states are handled.
4. If the app can run, look at it in a browser at a narrow and a wide size and
   take screenshots for the record.
5. Check existing docs: Storybook, a style guide, Figma links in the README, or an
   existing `DESIGN.md`. Those are stronger evidence than counts.

## Step 3. Classify the project

| Case | Signs | What to do |
| --- | --- | --- |
| Established | A token source exists, most values in components come from it, components are reused | Record the system as it is. Follow it. Do not restyle |
| Drifting | Tokens exist but many raw values bypass them, near-duplicate colours, copied components | Record the intended system. List the drift in section 12. Fix drift only in files the task touches |
| Greenfield | No token source, few UI files, or only framework defaults | Agree a direction with the user (section 1), then define tokens before the first screen |

A project can be mixed, for example an established admin area beside an
unstyled new feature. Record the established part and extend it to the new part.

## Step 4. Write DESIGN.md

- Copy [the template](design-md-template.md) when no `DESIGN.md` exists.
- Use the token names the code already uses. Do not rename tokens in the record.
- Cite the source file for each section.
- Put every value found in code but missing from the system into section 12 with
  its locations. Propose a decision for each: adopt, replace with the nearest
  token, or keep as an exception.
- Mark decisions you cannot infer as `TBD` and ask the user, especially the
  direction, the primary colour and the type families.
- Never change existing tokens or restyle existing screens as part of the intake.

## Step 5. Ask before changing the system

Bring the user a short summary: the case, the system found, the top drift items
and the open `TBD` questions. Changing a token, adding a colour or picking a new
type family is a design decision and needs their agreement. Record each answer
in the decision log.

## Greenfield direction

When there is no system, offer two or three distinct directions in words, each
with: adjectives, a reference product, a type pairing, a neutral and accent
colour, radius and density. Let the user choose. Then fill sections 2 to 6 of the
template before writing screens. Avoid the generic generated look listed in
[the principles](principles.md#18-visual-tells-of-generated-ui).

## Keeping it current

Run the scan again when styling changes, and compare the drift list with the
saved baseline. A UI change should not add new untraced values. Update the "Last
intake" line in `DESIGN.md` each time.
