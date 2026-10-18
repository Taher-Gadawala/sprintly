# Accessibility (FS2101-298)

Target: **WCAG 2.1 level AA** for every page a signed-in or signed-out person can reach.
This file says what was checked, what is automated, and the manual checklist the team runs before release.

## What the app does

| Area | What we did | Where |
|------|-------------|-------|
| Keyboard | Everything that works with a mouse works with the keyboard. First Tab stop is a **Skip to main content** link. Visible focus ring (3 px blue, white on the dark sidebar) on every control. | `static/css/style.css`, `templates/base.html` |
| Popups | Each popup is a dialog (`role="dialog"`, `aria-modal`, named from its button). Focus moves into it when it opens, **Tab stays inside**, **Esc closes it**, focus goes back to the button that opened it. | `static/js/a11y.js` |
| Confirm boxes | Native `<dialog>`: Esc cancels, focus starts on Cancel. | `static/js/ui.js` |
| Drag and drop | Optional. Every move can also be done with the buttons on the card. | `static/js/dragdrop.js` |
| Colour contrast | Text is at least **4.5:1** against its background. The brand orange `#EF5A0C` (3.4:1 with white) is only used for shapes. Buttons, badges and links use the darker `--primary-dark` `#B03F08`. | `static/css/style.css` |
| Labels | Every field has a programmatic label: wrapped `<label>`, `for`/`id`, or `aria-label`. | all templates |
| Headings | One `<h1>` per page, no skipped levels. | all templates |
| Charts | Each chart has an `aria-label`. The burndown has the forecast sentence as text, the velocity chart has a "Show the numbers as a table" section. | `sprint_active.html`, `board.html` |
| Icons and colour | Decorative icons are `aria-hidden`. Status is never colour only: every badge carries its word. | templates |
| Phones | No sideways scrolling at **375 px** wide on any page. Tables scroll inside themselves. | `static/css/style.css` |
| Language | `<html lang="en">`, a title on every page, the viewport meta tag. | `templates/base.html` |

## Automated checks (run on every `pytest`)

* `tests/test_contrast.py` reads the real stylesheet and fails if any listed text/background pair drops below 4.5:1.
* `tests/test_accessibility.py` renders the pages (admin, manager, member, signed out, errors, invite, reset) and fails on:
  an input with no name, a duplicate id, a link or button with no name, a chart with no description,
  two `<h1>`s, a skipped heading level, a table with no header cells, a missing skip link, a missing `lang`/title/viewport.

Before this sprint's work, a browser check found 41 unlabelled form fields, text at 2.96:1 and 3.42:1, and no skip link.

## Manual checklist (run once on the release build, record the result)

Test with the **deployed** site, in Chrome and one other browser. Write the date, your name and Pass / Fail for each line, and log every failure as a Jira `Bug:`.

| # | Check | How | Result |
|---|-------|-----|--------|
| 1 | Log in with the keyboard only | Tab to the fields, Enter to submit, no mouse | |
| 2 | Skip link | Press Tab once on any page: "Skip to main content" appears; Enter jumps to the page content | |
| 3 | Create a task with the keyboard | Board page, open "+ Add task" with Enter, fill, submit | |
| 4 | Popup behaviour | Open any popup: focus is inside it, Tab never leaves it, Esc closes it, focus returns to the button | |
| 5 | Move a task without a mouse | Use the Start / Review / Done buttons on a card | |
| 6 | Focus is always visible | Tab through a board page: you can always see where you are | |
| 7 | Zoom to 200% | Ctrl + (browser zoom): nothing is cut off, no content lost | |
| 8 | 375 px wide | Browser dev tools, iPhone SE size: no sideways page scroll on login, board, sprint, report, team, profile | |
| 9 | Screen reader quick pass | NVDA (Windows) or VoiceOver (Mac): log in, open the board, create a task, read the burndown. Fields are announced with their labels; charts have a description | |
| 10 | Colour only | Look at a board in greyscale (dev tools > rendering > emulate vision deficiencies): priority and stage are still readable from the words | |
| 11 | Error messages | Submit the login form empty and with a wrong password: the message is read out and sits next to the field | |
| 12 | Time limits | Nothing times out while you type. Toast messages fade after 5 s (10 s for errors) and can be dismissed earlier | |

Tools that help: the browser's own **Accessibility** panel in dev tools, the WebAIM contrast checker, and the Lighthouse accessibility audit (Chrome dev tools > Lighthouse).

## Known limits (be honest about these in the pitch)

* The toast messages disappear after 5 seconds (10 for errors). They can be dismissed, and screen readers hear them (`role="status"`), but someone who reads slowly could miss one.
* The Chart.js charts are canvas images. The text summaries above are the accessible version; individual points are not announced.
* The type-help "?" tooltip is mouse-hover only. The same explanation is in the option titles, and the four types are self-explanatory words.
* Fonts load from Google Fonts. If they are blocked the system font is used and the layout still works.
* English only.
