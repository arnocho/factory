# Design policy

This is the factory's rule, the same for every project it works on. It holds for any change a person
sees in a browser. The plan reads it to write the design contract, the builder to build to it, and the
product check to measure the result. A change nobody sees in a browser needs none of it.

## Whose design it is

Take the first of these that answers, and say in a line which one decided and where you read it.

1. What the work item states: a direction, a reference, a picture to match.
2. The project's design document, and the tokens and components it names.
3. The screens that exist. Measure the nearest element of the same kind (its sizes, spaces, radius,
   colours, type) and match it.
4. Where all three are silent: the floor below, the colours and the type the project already has, and
   a light screen before a dark one.

The project keeps one design. Add no colour, font, icon set, radius or shadow it does not already have,
unless the item asks for it.

A reference shows an effect. Say what creates that effect (a full-width colour, one large headline, one
plain choice) and compose it from the project's own elements. Its layout is copied only when the item
says to match it.

## The design contract

The plan writes it for the builder, in a few lines. It is the builder's: the checks do not receive the
plan, and they hold the change to the item, the project's design and the floor.

- **Place.** Where the change lives, on the narrowest and on the widest screen the project supports.
- **Tokens.** Each colour, type size, space, radius and shadow by the project's own name for it. A raw
  value only where the project has no token, and then a value on its scale.
- **Sizes.** Of what is added, with the size of each control's target.
- **States.** The ones the plan decided, each with what a person sees.
- **Motion.** What moves, for how long, and what happens under reduced motion.
- **Words.** The exact text shown: short, concrete, in the product's tone, with one name for one thing.

## The floor

It holds in every project, for what the change adds or alters. Where the item or the project's design
document sets its own measure for one of these lines, that measure holds.

- **Contrast.** Text reaches 4.5:1 against what is behind it, and large text (24 px, or 18.66 px in
  bold) reaches 3:1. What identifies a control or its state, an icon that carries meaning and the focus
  ring reach 3:1 against what is next to them. A control that is switched off is exempt.
- **Keys.** Each control is reached and used with the keyboard, has a text name, and shows a focus ring
  whose four sides are visible.
- **Targets.** A control's target is at least 24 by 24 px, or stands 24 px clear of other targets. A
  link inside a sentence is exempt. Where the project names a larger target, such as 44 px, that holds.
- **Nothing is cut.** At each width measured, with each part that folds both open and closed: the page
  does not scroll sideways, nothing the change adds is cut by a container that clips or by the edge of
  the screen, and no text is cut.
- **Colour is never the only sign.** What a colour tells is also told by a word, an icon or a shape.
- **Reduced motion.** Under `prefers-reduced-motion`, what moved changes at once.
- **Nothing jumps by itself.** What appears without the person's action does not move what they are
  about to press.

## Consistency

- Two elements of the same kind share their measures: the same padding, radius, type size and colour.
- Spaces, sizes and radii sit on the project's scale. Edges that look aligned are aligned to the pixel.
- One primary action in a view, and the accent colour is kept for it.
- Size, weight and space set the order of what is read, before colour and boxes do. A gradient, a
  shadow, a border or an icon that carries no meaning is left out.

## Defaults to refuse

A screen built with no direction falls into the same few choices, and a person reads them as made by a
machine. They count only where the first three sources above are silent and the choice is yours. A
project that already makes one of these choices keeps it.

- the same overused typeface for everything, and a purple-to-blue gradient;
- a card inside a card, and grey text on a coloured background;
- a small label in capitals above every heading, and an icon tile above every title;
- one coloured or italic word in a headline, and pill buttons everywhere;
- a number (01, 02, 03) in front of every section.

Build the screen around the one thing a person came to do there, in the project's own type and colours.

## Measured in the browser

The builder measures before it ends, and the product check measures again. Measure what the change adds
or alters, once at each width, and give each number in one line of your result.

- **Widths.** The narrowest and the widest the project names, plus any the item names. Where the
  project names none, 360 and 1440 px (`agent-browser set viewport`).
- **Overflow.** The page's `scrollWidth` equals its `clientWidth`. No added element is cut by an
  ancestor that clips or by the edge of the screen. No added text has a `scrollWidth` larger than its
  `clientWidth`.
- **Contrast.** In the state a person reads it, after the hover or the focus when it shows only then.
  Against the colour that is really behind it: where the element's own background is clear or partly
  clear, the first solid colour under it. Convert both colours to sRGB and use the WCAG formula.
- **Targets.** The box of each control, and the gap to its neighbours.
- **Focus.** Press Tab to each control. The ring is the control's box grown by the outline's offset and
  width (`agent-browser get styles`): it lies inside every ancestor that clips and inside the screen,
  on all four sides.
- **Neighbours.** The computed padding, radius, type size and colour, beside those of the nearest
  element of the same kind.
- **Pointer.** Use the browser's own pointer (`agent-browser mouse`, `hover`, `click`). A `click()` that
  a script calls on the element skips what a pointer does: it shows nothing about a pointer.
- **A picture to match.** When the item gives one, bring the page to the same state at the same size,
  and compare it region by region. Name each difference with its measure.

## What returns a change

- A line of the floor that what the change adds or alters does not meet returns the change. What was
  already so before the change is noticed, never returned.
- A difference from what the item itself states returns the change.
- A difference from the project's design or from a neighbour of the same kind is a note of the product
  check. The review holds the change to the project's design document, as `review.md` says.
- A default to refuse, and taste beyond what the item and the project's design state, are always notes.
