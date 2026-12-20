# UI/UX principles

These are the working rules behind every screen. Each section gives the rule,
why it holds, and a check you can run. When a rule conflicts with the project's
`DESIGN.md`, follow `DESIGN.md` and note the conflict. When two rules conflict,
the user's task wins over decoration and accessibility wins over style.

Contents: 1 perception · 2 hierarchy · 3 layout and spacing · 4 typography ·
5 colour · 6 surfaces and shape · 7 components and consistency · 8 interaction
and feedback · 9 forms · 10 cognition and flow · 11 states · 12 accessibility ·
13 motion · 14 responsive · 15 words · 16 data display · 17 heuristic checklist ·
18 visual tells of generated UI · 19 sources.

## 1. Perception and grouping (Gestalt)

People see structure before they read. Use that structure on purpose.

- **Proximity.** Items close together read as one group. Space inside a group
  must be clearly smaller than space between groups: a label sits nearer its
  field than the previous field does.
- **Similarity.** Items that look alike are taken to behave alike. Give one
  style to one meaning. A link must not look like a heading, and two button
  styles must not do the same job.
- **Common region.** A shared background or border groups content. Use a region
  only when spacing alone cannot show the group. Do not put boxes inside boxes.
- **Connectedness.** Lines, steps and connectors relate items more strongly than
  proximity does. Use them for sequences and relationships, not decoration.
- **Simplicity (Prägnanz).** People read the simplest shape they can. Prefer
  plain shapes and clean edges to ornament.
- **Figure and ground.** The content in focus must separate clearly from what is
  behind it: modals over a dimmed page, menus over content.
- **Isolation (Von Restorff).** The one thing that differs gets noticed. Spend
  that difference on the primary action or the critical message, once per view.

Check: blur the screenshot or squint. The groups and the single focal point must
still be visible.

## 2. Visual hierarchy

Hierarchy tells people what to look at first, second and last.

- Rank the content before styling it: primary, secondary, supporting.
- Show rank with size, weight, colour contrast, position and space, in roughly
  that order of strength. Use the fewest levers that work. Bold and large and
  coloured at once is shouting.
- Calm the secondary content before you enlarge the primary content. Grey
  supporting text and quieter buttons usually beat a bigger headline.
- One primary action per view. Other actions are secondary (outlined or neutral)
  or tertiary (text). A destructive action looks destructive but is not primary
  unless deletion is the task.
- Put the key content where eyes land: the top-left for left-to-right languages,
  first and last in a list (serial position effect).
- Labels are supporting, values are primary. In a stat, the number leads and
  the label recedes.

Check: name the first, second and third thing a new user will notice. They must
match your ranking.

## 3. Layout, grid and spacing

- **Spacing scale.** Use one scale based on 4 or 8 pixels, for example
  4, 8, 12, 16, 24, 32, 48, 64, 96. No values off the scale. Steps grow larger
  as values grow, so neighbouring sizes stay clearly different.
- **Inner smaller than outer.** Padding inside a component is smaller than the
  gap around it. Space between sections is larger than space within them.
- **Grid.** Align to a column grid (commonly 12 columns on desktop, 4 on mobile)
  with consistent gutters. Shared left edges create order. Every element aligns
  to something.
- **Width.** Cap reading content at about 60–75 characters per line. Forms and
  settings do not need to fill a wide screen. Let empty space stay empty.
- **White space is structure.** Start with too much space and remove it. Cramped
  layouts read as cheap. Generous layouts read as considered.
- **Density.** Pick a density for the product (comfortable for consumer and
  marketing, compact for data-heavy tools) and keep it. Dense is fine when the
  hierarchy stays clear.
- **Rhythm.** Repeat the same vertical gaps between equivalent elements so the
  page has a steady rhythm.

Check: every margin, padding and gap in the diff is a scale value. Edges line up.

## 4. Typography

- **Families.** One family is enough. Two at most: for example one for headings
  and one for text, or one for text and a monospace for code and data. Choose
  them deliberately and record why in `DESIGN.md`.
- **Scale.** Use a fixed type scale (for example a 1.2 or 1.25 ratio, or a
  hand-tuned list such as 12, 14, 16, 18, 20, 24, 30, 36, 48). Around six to
  eight sizes cover most products.
- **Body text.** 16px is the web default for reading text. Avoid going below
  14px for UI text and 12px for anything at all.
- **Line height.** About 1.4–1.6 for body text, tighter (1.1–1.3) for large
  headings. Longer lines need more line height.
- **Weight.** Two or three weights (regular, medium or semibold, bold). Use
  weight and colour for hierarchy before size.
- **Letter spacing.** Slightly tighter for large headings, slightly looser for
  small all-caps labels. Leave body text at the default.
- **Numbers.** Use tabular figures in tables, prices and timers so digits align.
- **Alignment.** Left-align text in left-to-right languages. Centre only short
  headings and single lines. Never justify UI text.

Check: every font size, weight and family in the diff comes from the scale.

## 5. Colour

- **Roles, not hues.** Define colours by role: background, surface, raised
  surface, border, text (primary, secondary, muted, inverse), primary action,
  focus ring, and the status colours success, warning, danger and info. Code
  uses role tokens, never raw hex values.
- **Neutrals do most of the work.** Most of the UI is greys. Tint the greys
  slightly toward the brand hue so they do not look dead.
- **Balance.** Roughly 60% dominant neutral, 30% secondary, 10% accent. The
  accent is for actions and key states, not decoration.
- **Scales.** Each hue gets a stepped scale (for example 50 to 950) so hover,
  pressed, subtle background and border variants come from the same family.
- **Meaning.** Never use colour as the only signal. Pair status colour with an
  icon, a label or a pattern.
- **Contrast.** Body text at least 4.5:1 against its background. Large text
  (24px, or 18.7px bold) and essential UI parts such as borders of inputs, icons
  and focus rings at least 3:1. Check placeholder and disabled-looking text too.
- **Dark mode.** Design it, do not invert it. Use dark greys rather than pure
  black, reduce saturation of accents, express elevation by lighter surfaces
  instead of shadows, and recheck every contrast pair.

Check: no raw colour literals outside the token file. Every text and background
pair meets its contrast ratio.

## 6. Surfaces, depth and shape

- **Elevation.** Define a small set of levels (flat, raised, overlay, modal).
  Each level has one shadow or one surface shade. Higher means closer to the user.
- **Borders or shadows.** Pick one primary way to separate surfaces. Mixing heavy
  borders with heavy shadows adds noise.
- **No nested cards.** A card inside a card inside a panel hides the content.
  Use spacing, dividers or headings to divide the inside of a surface.
- **Radius.** One radius scale (for example 4, 8, 12, and full for pills).
  Nested corners use a smaller radius inside a larger one. The radius sets the
  personality: small is precise and technical, large is soft and friendly. Pick
  one and keep it.
- **Icons.** One icon set, one stroke weight, one sizing grid. Icons support
  labels. They replace labels only for universal actions such as close or search,
  and then they need an accessible name.

## 7. Components and consistency

- **Reuse first.** Use the existing component. Extend it with a variant only when
  the need recurs. A one-off copy that differs slightly is the main source of
  drift.
- **Same job, same look.** One pattern per behaviour across the product:
  confirmations, toasts, empty states, filters, pagination, date input.
- **Conventions (Jakob's law).** People expect your product to work like the ones
  they already use. Logo top-left goes home, a magnifier means search, the cart
  is top-right. Follow platform conventions (Apple Human Interface Guidelines,
  Material Design) unless you have tested a better idea.
- **Affordances and signifiers.** What can be clicked must look clickable, and
  what cannot must not. Links are distinguishable without hover. Buttons look
  like buttons.
- **Button hierarchy.** Primary, secondary, tertiary and destructive styles,
  defined once. Label buttons with verbs that name the outcome.
- **Variants are a budget.** Limit sizes and variants per component. Each new
  variant needs a reason recorded in `DESIGN.md`.

## 8. Interaction and feedback

- **System status.** Every action gets a response: under 100 ms feels instant,
  up to 1 s needs no indicator, longer needs a spinner or skeleton, beyond about
  10 s needs progress and a way to cancel. Aim to respond within 400 ms (the
  Doherty threshold) so people stay in flow.
- **Optimistic updates** for low-risk actions, with rollback and a clear message
  on failure.
- **Target size and distance (Fitts's law).** Hit areas at least 24 by 24 CSS
  pixels (WCAG minimum), 44 by 44 recommended for touch. Frequent actions are
  larger and closer to where the user already is.
- **Choices (Hick's law).** Decision time grows with the number of options.
  Reduce options, group them and highlight a recommended default.
- **Control and freedom.** Clear exits from every flow, undo for destructive or
  bulk actions, and back navigation that keeps state.
- **Error prevention.** Good defaults, constraints that make invalid input
  impossible, and confirmation for irreversible actions. Prefer undo to
  confirmation dialogs for frequent actions.
- **Shortcuts.** Keyboard shortcuts and bulk actions for frequent tasks, without
  getting in the way of new users.
- **Hover is extra.** Never put essential information or actions only on hover.
  Touch screens have no hover.

## 9. Forms

- One column. Labels above fields, always visible. Placeholders are examples,
  never labels.
- Group related fields under headings. Ask only for what is needed. Mark the
  optional fields or the required ones, whichever is fewer, and do it consistently.
- Use the right input type and autocomplete attribute so mobile keyboards and
  password managers work.
- Validate on blur or submit, not on every keystroke. Put the error next to the
  field, say how to fix it, and keep what the user typed.
- Do not ask for the same information twice in one flow (WCAG 3.3.7).
- The primary button is at the end of the form, labelled with the outcome
  ("Create invoice", not "Submit"). Disable it only with a visible reason.
  Prevent double submission.

## 10. Cognition and flow

- **Cognitive load.** Remove anything that does not help the task. Every extra
  element competes with the important ones.
- **Working memory (Miller's law).** People hold only a few things in mind at
  once. Chunk long content (phone numbers, steps, settings) into small groups.
- **Recognition over recall.** Show options, recent items and examples instead
  of making people remember them.
- **Progressive disclosure.** Show the common path first. Put advanced options
  behind a clear control. Split long flows into steps with visible progress.
- **Conservation of complexity (Tesler's law).** Complexity has to live
  somewhere. Let the system carry it (smart defaults, inference) rather than
  the user.
- **Mental models.** Match how users think the thing works, using their words
  and their order of steps.
- **Goal gradient and Zeigarnik effect.** People push harder near the end and
  remember unfinished tasks. Show progress, and let them resume where they
  stopped.
- **Peak-end rule.** People judge an experience by its best or worst moment and
  its end. Make success moments and completion screens clear and satisfying.
- **Simplicity (Occam's razor) and focus (Pareto).** Design for the frequent
  80% of use first. Remove elements until removing more would hurt.
- **Robust input (Postel's law).** Accept varied input formats (spaces in card
  numbers, different date styles) and normalise them yourself.
- **Aesthetic-usability effect.** Polished interfaces are perceived as easier to
  use and are forgiven more. Polish is part of usability, not extra.

## 11. States and edge cases

Design every state, not only the happy one:

- First use (empty, with guidance and a first action), no results, filtered to
  nothing (with a way to clear the filter).
- Loading: skeletons shaped like the content for layout areas, spinners for
  short actions. Avoid layout shift when content arrives.
- Partial data, slow network, offline, error with retry, permission denied,
  not found, and success.
- Long names, long translations, huge numbers, zero, one and many items, missing
  images and avatars.
- Destructive results: what happens to related data, and how to undo it.

## 12. Accessibility (WCAG 2.2 AA)

- Use semantic HTML first: real buttons, links, headings in order, lists, labels,
  landmarks. Use ARIA only to fill gaps.
- Contrast: 4.5:1 for text, 3:1 for large text and essential UI parts (1.4.3,
  1.4.11).
- Keyboard: everything works by keyboard in a logical order, focus is always
  visible (2.4.7) and never hidden under sticky headers or banners (2.4.11).
  Dialogs trap focus while open and return it on close.
- Target size at least 24 by 24 CSS pixels or enough spacing around it (2.5.8).
  Dragging always has a single-pointer alternative (2.5.7).
- Reflow at 320 CSS pixels wide without horizontal scrolling (1.4.10). Text
  resizes to 200% without loss (1.4.4). Custom text spacing does not break the
  layout (1.4.12).
- Images have meaningful alternative text, or empty alt text when decorative.
  Icon buttons have accessible names.
- Announce dynamic changes (toasts, validation, loaded results) through live
  regions. Errors are linked to their fields.
- Sign-in does not require solving a cognitive test such as remembering or
  transcribing a code without allowing paste or a password manager (3.3.8).
- Respect reduced motion and never flash more than three times per second.

## 13. Motion

- Motion explains change: where something came from, where it went, what is
  related. If it explains nothing, remove it.
- Durations: about 100–150 ms for small feedback such as hover and press,
  200–300 ms for panels and dialogs, rarely more than 400 ms.
- Ease out when things enter, ease in when they leave. Avoid linear movement
  for UI elements.
- Animate transform and opacity, not layout properties.
- With reduced motion requested, replace movement with a fade or an instant change.

## 14. Responsive design

- Start from the smallest screen and add layout as space grows.
- Use a few content-driven breakpoints recorded in `DESIGN.md`, not one per device.
- Reflow rather than shrink: stack columns, turn tables into lists or allow
  horizontal scrolling inside the table only, move secondary navigation into a menu.
- Keep touch targets large on mobile, and keep primary actions within thumb reach.
- Test at 320, 375, 768, 1024 and 1440 pixels wide and at 200% zoom.

## 15. Words in the interface

- Use the user's vocabulary and the product's own nouns, the same word for the
  same thing everywhere.
- Buttons name the outcome with a verb ("Save changes", "Send invoice"). Avoid
  "OK", "Submit" and "Click here".
- Errors say what happened, why if it helps, and what to do next, without blame
  and without codes alone.
- Empty states say what goes here and offer the first action.
- Sentence case for labels and headings unless the product has decided otherwise.
- Cut filler: "Easily", "Seamlessly", "Unlock the power of", "Welcome to your
  dashboard". Say what the screen does.

## 16. Data display

- Right-align numbers in tables and use tabular figures. Left-align text.
- Units in headers rather than in every cell. Consistent decimals per column.
- Sticky headers and a clear sort indicator for long tables. Keep filters,
  sorting, pagination and export on one shared state.
- Charts: pick the form for the question (trends as lines, comparisons as bars,
  parts of a whole only when there are few parts). Label directly instead of
  using distant legends. Start bar axes at zero.
- Format dates, currency and large numbers for the user's locale.

## 17. Usability heuristic checklist

Use these ten checks (after Nielsen) in every review:

1. Is the system's status visible?
2. Does it speak the user's language and follow real-world order?
3. Can the user exit, undo and go back?
4. Is it consistent internally and with platform conventions?
5. Does it prevent errors before they happen?
6. Can the user recognise options rather than recall them?
7. Are there shortcuts for frequent users?
8. Is every element necessary?
9. Do error messages explain the problem and the fix?
10. Is help available in context when needed?

## 18. Visual tells of generated UI

These patterns make a screen look machine-made. Each one is allowed only when
`DESIGN.md` explicitly chooses it.

| Tell | Do instead |
| --- | --- |
| Purple-to-blue or rainbow gradient backgrounds and text | Solid brand surfaces. Use a gradient only as a recorded brand asset |
| Hero with a centred headline, subtitle and two buttons, over a blurred blob | Lead with the product itself: a real screenshot, the task, or the data |
| Three or four identical feature cards with an icon, a title and two lines | Vary the layout to fit the content: a list, a comparison, a single strong example |
| Everything centred | Left-aligned layout on a grid. Centre only short, isolated content |
| Emoji as icons or in headings | The project's icon set, or no icon |
| Glassmorphism, glows, neon shadows, heavy blur | The defined elevation levels |
| Rounded corners and soft shadows on every element | The radius and elevation scales, applied by role |
| Default font stack without a decision | A chosen family recorded in `DESIGN.md` |
| Invented metrics, fake testimonials, lorem ipsum, placeholder avatars | Real or clearly synthetic data in the product's domain |
| Marketing filler ("Supercharge your workflow") | A specific statement of what the screen does |
| Dashboard of cards with big numbers and no comparison | Numbers with context: period, change and target |
| Many accent colours fighting each other | One accent, used for actions and key states |
| Decorative icons beside every label | Icons only where they speed recognition |

## 19. Sources

Paraphrased and combined from these references. Read them for depth:

- Figma, UI design best practices: https://www.figma.com/resource-library/ui-design-principles/
- Laws of UX (Jon Yablonski): https://lawsofux.com/
- Nielsen Norman Group, 10 usability heuristics: https://www.nngroup.com/articles/ten-usability-heuristics/
- W3C, WCAG 2.2: https://www.w3.org/TR/WCAG22/
- Apple Human Interface Guidelines: https://developer.apple.com/design/human-interface-guidelines/
- Material Design 3: https://m3.material.io/
- Refactoring UI (Wathan and Schoger), on hierarchy, spacing and colour scales
- Butterick's Practical Typography: https://practicaltypography.com/
