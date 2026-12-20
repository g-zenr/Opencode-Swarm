# UI review rubric

Review each changed screen at a narrow width (375px) and a wide width (1440px),
with real or realistic synthetic data. Mark each row PASS, CHANGES or N/A, and
give the location and a concrete fix for every CHANGES. Section numbers refer to
[the principles](principles.md).

| Area | Question | Principles |
| --- | --- | --- |
| System | Does every colour, size, space, radius, shadow and font trace to `DESIGN.md`? Did the change add untraced values (compare intake drift before and after)? | 3–6 |
| Components | Were existing components reused? Is every new component or variant recorded with a reason? | 7 |
| Purpose | Is the screen's task clear within five seconds? Is there exactly one primary action? | 2 |
| Hierarchy | Do the first, second and third things noticed match the intended ranking? Does the squint test show clear groups? | 1, 2 |
| Layout | Are edges aligned to the grid? Is spacing inside groups smaller than between them? Is line length readable? | 3 |
| Typography | Are sizes and weights from the scale? Is body text at least 16px for reading? Are numbers tabular where they align? | 4 |
| Colour | Is the accent reserved for actions and key states? Is colour never the only signal? Do all pairs meet contrast? | 5 |
| States | Are empty, loading, error, denied, partial and success states present? Do long text and many items still fit? | 11 |
| Interaction | Does every action give feedback? Are targets at least 24px (44px on touch)? Is there undo or confirmation for destructive actions? | 8 |
| Forms | Labels above fields, errors at the field with a fix, input types and autocomplete set, no double submission? | 9 |
| Accessibility | Keyboard order, visible focus, accessible names, reflow at 320px, 200% zoom, reduced motion? | 12, 13 |
| Responsive | Does the layout reflow rather than shrink? Are primary actions reachable on mobile? | 14 |
| Words | Product vocabulary, verb labels, helpful errors, no filler? | 15 |
| Generated look | Are any tells from the table in section 18 present without a recorded decision? | 18 |
| Heuristics | Do the ten checks in section 17 pass? | 17 |

Finish with the overall verdict, the one change that would improve the screen
most, and any `DESIGN.md` update the review found necessary.
