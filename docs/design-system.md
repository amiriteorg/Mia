# Mia · Design v2

The home is a place to return to. A single light hangs over still water.
Her greeting and latest diary entry should read like lines from a letter.
Leave the silence around them intact.

## Light and type

- Use warm obsidian `#0C0B0E` at the edges. Build depth from a distant,
  low-contrast horizon, a soft pool of light and a foreground in shadow.
  Keep scenery static. No second source of light competes with the orb.
- Use warm white `#FAF6F1` for text. Set structural text at 60% over
  obsidian, raising opacity where glass needs it for 4.5:1 contrast.
  Champagne `#E8C8B8` is the only accent. Light and shade it for the
  mesh, actions, focus and status. Write the status beside the dot.
  The optional daylight theme reverses the value scale on warm paper.
- Use locally served Newsreader for Mia's words, the wordmark and titles.
  Set the greeting at 42–76px, diary at 20–24px, live speech at 26–40px.
  Use Geist at 14–16px for controls and 13px for secondary context.
  Sentence case everywhere. Use tabular numbers for elapsed time.
- Work on a 4px grid with 16–24px phone gutters, 32–48px desktop gutters.
  Constrain reading widths to 60–70 characters. Support zoom, dynamic
  viewport height, safe areas and scrolling on short screens.

## Surfaces and actions

1. **Home.** The mesh takes roughly half the hero. Its translucent folds
   have no outline, initials or tap target. Follow with a time-aware
   greeting and exactly two actions, **Talk to Mia** and **Type**.
   Keep history and settings reachable in the frame. Count every visible
   interactive element including navigation and any active timer. Seven
   is the ceiling. Show only a genuine diary entry with its timestamp.
   Omit the panel when absent. Never invent a thought on failure.
2. **History and text.** Threads live once in a dismissible sidebar.
   Type opens and focuses the composer. Retain the draft on return.
   Keep the selected remote provider visible when it affects a send.
3. **Live.** Reuse the same landscape, mesh and type. Drive the mesh with
   measured speech energy. Keep call state, captions, interruption,
   mute and hang-up clear. Move adjustments into the drawer.
4. **Settings.** One contextual drawer groups personality, mode, voice
   and mind. Keep less frequent controls in disclosures. Only Settings →
   Inspector shows technical measurements, timing and model diagnostics.
   Apply the same type and surfaces to studio, search and error states.
5. **Shape.** Rectangular glass at 4–8% white with a 1px inner highlight
   fading down the edge. Small corner radii, solid hairlines, generous
   spacing. Reserve the capsule for the primary action. Secondary actions
   use quiet icons and text. Use a visible focus ring, named controls,
   44px touch targets and text equivalents for state.

## Movement and review

Use a damped spring for opening panels. Only the orb breathes at rest.
Stop rendering it offscreen or in a hidden tab. Reduce Motion freezes
the mesh and skips transitions. Under permission denial or a lost
connection show a recoverable, readable state.

Capture the served build at desktop and phone sizes in `docs/design/`.
Use synthetic test fixtures for personal content. Count controls in the
viewport, check keyboard paths and motion preferences, and record the
results in `reports/`. The owner decides whether the design passes.
