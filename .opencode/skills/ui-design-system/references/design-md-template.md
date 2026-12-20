# DESIGN.md template

Copy everything below the line into `DESIGN.md` at the project root. Fill it from
the intake. For an existing project, cite the file each token comes from and keep
the names the code already uses. Write `TBD` for undecided values. Delete hints in
angle brackets once a section is filled.

---

# Design system

<One paragraph: what the product is, who uses it and in what setting (desk, phone,
on the move), and the feeling the interface should give. Example: "An internal
payroll tool used all day by finance staff on desktop. Calm, dense, precise.">

- **Status:** established | drifting | greenfield
- **Last intake:** <date and the command used>
- **Source of truth:** <path to the token file or theme, for example
  tailwind.config.ts, src/styles/tokens.css, theme.ts>
- **Component library:** <path or package, for example src/components/ui, MUI v6>

## 1. Direction

<Three to five adjectives, and the ones to avoid. Example: "precise, quiet,
trustworthy. Not playful, not flashy.">

- **References:** <two or three real products whose feel is close, and what to
  take from each>
- **Density:** comfortable | compact
- **Personality levers:** radius <small/medium/large>, contrast <soft/strong>,
  imagery <none/product screenshots/illustration/photography>

## 2. Colour

Code uses role tokens only. Raw values live here and in the source file.

| Role | Token | Light | Dark | Use |
| --- | --- | --- | --- | --- |
| Background | <bg> | | | Page background |
| Surface | <surface> | | | Cards, panels |
| Raised surface | <surface-raised> | | | Menus, popovers |
| Border | <border> | | | Dividers, input borders |
| Text primary | <text> | | | Body and headings |
| Text secondary | <text-muted> | | | Supporting text |
| Primary | <primary> | | | Primary actions, links, selection |
| Primary foreground | <primary-fg> | | | Text on primary |
| Focus ring | <ring> | | | Keyboard focus |
| Success | <success> | | | |
| Warning | <warning> | | | |
| Danger | <danger> | | | Destructive actions, errors |
| Info | <info> | | | |

- **Contrast checked:** <list the pairs and ratios, minimum 4.5:1 text, 3:1 UI>
- **Accent budget:** <where the primary colour may appear>

## 3. Typography

- **Families:** <heading>, <body>, <mono>. Reason: <why these>
- **Loading:** <self-hosted, Google Fonts, system>, fallback stack <...>

| Token | Size / line height | Weight | Use |
| --- | --- | --- | --- |
| display | | | Marketing hero only |
| h1 | | | Page title |
| h2 | | | Section title |
| h3 | | | Subsection, card title |
| body | 16 / 24 | 400 | Default text |
| small | | | Supporting text, table cells |
| caption | | | Labels, metadata |

- **Numbers:** tabular figures in <tables, prices, timers>

## 4. Spacing and layout

- **Base unit:** <4 or 8> px. **Scale:** <4, 8, 12, 16, 24, 32, 48, 64>
- **Grid:** <columns, gutter, page margin> per breakpoint
- **Content width:** reading <max width>, app shell <max width or full>
- **Breakpoints:** <names and min widths>
- **Rules:** padding inside components <values>, gap between sections <values>

## 5. Shape and depth

- **Radius:** <small, medium, large, full> and where each applies
- **Elevation:** <flat, raised, overlay, modal> with the shadow or surface for each
- **Separation:** borders | shadows | surface shades (choose one as primary)
- **Icons:** <set>, <stroke width>, sizes <16, 20, 24>

## 6. Motion

- **Durations:** fast <ms>, base <ms>, slow <ms>
- **Easing:** enter <curve>, exit <curve>
- **Reduced motion:** <what replaces movement>

## 7. Components

List each shared component, its location and its allowed variants. A component
not listed here is not part of the system yet.

| Component | Path | Variants | Notes |
| --- | --- | --- | --- |
| Button | | primary, secondary, ghost, destructive; sm, md | One primary per view |
| Input | | | Label above, error below |
| Select | | | |
| Dialog | | | Focus trap, returns focus |
| Toast | | | Live region |
| Table | | | Numbers right-aligned |
| Empty state | | | Explains and offers the first action |

## 8. Patterns

<How the product handles each recurring situation, so every screen does it the
same way.>

- **Page layout:** <header, navigation, content structure>
- **Forms:** <validation timing, required marking, button placement>
- **Loading:** <skeleton or spinner, where>
- **Errors:** <inline, banner, toast, page>
- **Empty states:** <structure>
- **Destructive actions:** <undo or confirm>
- **Notifications:** <toast placement and duration>

## 9. Voice and words

- **Tone:** <for example plain, direct, friendly but not cute>
- **Terms:** <product nouns and the words never to use for them>
- **Capitalisation:** sentence case | title case
- **Button labels:** verb plus object

## 10. Accessibility

- **Target:** WCAG 2.2 AA
- **Focus style:** <description>
- **Minimum target size:** <24 or 44 px>
- **Known gaps:** <list with owners>

## 11. Do not

<Project-specific bans, for example: no gradients, no emoji, no nested cards,
no new colours outside section 2, no one-off spacing values.>

## 12. Drift and exceptions

<From the intake: values used in code that are not in this file, with location
and decision (adopt into the system, replace, or keep as a recorded exception).>

| Value | Where | Decision |
| --- | --- | --- |

## 13. Decision log

| Date | Decision | Reason | Asked |
| --- | --- | --- | --- |
