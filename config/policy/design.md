# Design policy

This is the factory's rule, the same for every project it works on. It holds for any change a person
sees in a browser. The plan reads it to write the design contract, the builder to build to it, and the
product check to measure the result. A change nobody sees in a browser needs none of it.

It asks for two things. What a person sees is right: the floor below, measured. And a new screen is
worth looking at: it gets one strong idea.

## Whose design it is

Take the first of these that answers, and say in a line which one decided and where you read it.

1. What the work item states: a direction, a reference, a picture to match.
2. The project's design document, and the tokens and components it names.
3. The screens that exist. Measure the nearest element of the same kind (its sizes, spaces, radius,
   colours, type) and match it.
4. Where all three are silent: the floor below, the colours and the type the project already has, and
   a light screen before a dark one.

The project keeps one identity: its colours, its typefaces, its icons, its voice. Add none it does not
already have, unless the item asks for it. Scale, composition, space and motion are not the identity.
On a new screen they are yours to decide, within what the item says and what the project's design
document says for the whole product.

A design document was written for the screens that existed then. A line of it that speaks for the whole
product (its colours, its typefaces, what it avoids) holds on every screen. A line that describes one
screen holds for that screen. Where a line for the whole product stands in the way of an idea, keep the
line and take another idea: only the item lifts it. When the project has such a document, what a new
screen establishes is added to it in the same change.

A reference shows an effect. Say what creates that effect (a full-width colour, one large headline, one
plain choice) and compose it from the project's own elements. Its layout is copied only when the item
says to match it.

## Which kind of change it is

- **A change inside a screen that exists** takes that screen's design: the measures of its neighbours
  of the same kind, and nothing restyled that the item does not name. A dialog, a panel or an empty
  state added to a screen is a change inside it.
- **A new screen that presents** is a page at a new address, or one that takes the whole place of a
  page that exists, and it shows the product, a part of it or a result: a home page, an about page, a
  first-run screen. It gets one strong idea, as below, whether or not the item asks for it.
- **A new screen a person works in** (a form, a table, an editor, a list of settings) has its idea
  given: the thing worked on takes the most room, and the controls stay out of its way.
- **A new screen of long prose** that a person came to read (terms, documentation, a changelog) is set
  for reading: a line length that reads well, a clear order, and nothing else. A page that presents the
  product is never one of these, however much text it holds.

## A new screen that presents gets one strong idea

The plan chooses the idea and the builder builds it. A person who saw the screen once can say what was
on it.

- **One idea, in one sentence.** It comes from what the product is or does, never from decoration:
  "the headline is as wide as the screen", "what the product makes fills the first view", "one number
  set huge, and everything else small". One idea, not several.
- **The first view carries it.** What a person sees before any scroll has one place the eye goes
  first, and that place is the idea. The main action is in that view.
- **The means, in this order.** Scale: type and elements far larger, or far smaller, than a default
  page sets them, outside the project's scale when the idea needs it. Composition: off centre, edge to
  edge, one element over another, or one that runs past the edge on purpose. Colour: the project's
  own, at full strength, on a large surface. Motion: one moment that belongs to this screen, where
  something answers the pointer or arrives.
- **The product is the picture.** Show what the product makes, drawn by the project's own code or
  data, before any illustration or stock picture.
- **Few words.** A headline of a few words that says what the person gets, and no sentence that could
  sit on another product's page.
- **A small screen gets the idea too**, composed again for its width, never the wide screen shrunk.
- **Never a plain first view.** At the widest width, in a view 900 px high, a first view is plain when
  both are so: the largest text is under four times the size of the paragraphs, and no single element
  other than text (a picture, a drawing, a band of colour, the product's own output) covers two thirds
  of the view. A plain first view is returned, whatever else the screen holds.

The idea changes how the screen looks, never what it does: it adds no feature the item does not name.

## The design contract

The plan writes it for the builder, in a few lines. It is the builder's: the checks do not receive the
plan, and they hold the change to the item, the project's design and the floor.

- **Idea.** For a new screen that presents: the idea in one sentence, and what carries it in the first
  view.
- **Place.** Where the change lives, on the narrowest and on the widest screen the project supports.
- **Tokens.** Each colour, type size, space, radius and shadow by the project's own name for it. A raw
  value only where the project has no token, and then a value on its scale. A size the idea sets
  outside that scale is named here.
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
  the screen, and no text is cut. Decoration may be cut: an element that holds no control and is hidden
  from a screen reader, as long as the page makes no scroll.
- **Colour is never the only sign.** What a colour tells is also told by a word, an icon or a shape.
- **Reduced motion.** Under `prefers-reduced-motion`, what moved changes at once.
- **Nothing jumps by itself.** What appears without the person's action does not move what they are
  about to press.

## Consistency

- Two elements of the same kind share their measures: the same padding, radius, type size and colour.
- Spaces, sizes and radii sit on the project's scale, apart from a size a new screen's idea sets.
  Edges that look aligned are aligned to the pixel.
- One primary action in a view. Among the controls, the accent colour is kept for it.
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
- **First view.** For a new screen that presents: what shows before any scroll, at the widest width in
  a view 900 px high and at the narrowest in a view 640 px high. At the widest, give two numbers: the
  size of the largest text divided by the size of the paragraphs, and the share of the view that the
  largest single element other than text covers. Say in one line where the eye goes first.
- **Overflow.** The page's `scrollWidth` equals its `clientWidth`. Apart from decoration, no added
  element is cut by an ancestor that clips or by the edge of the screen, and no added text has a
  `scrollWidth` larger than its `clientWidth`.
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
- A line of the item that is not met returns the change. A word of taste in the item (striking, modern,
  playful) guides the plan and the builder: a check returns only what it can show, a measure or a line
  that is not met.
- A new screen that presents and has a plain first view, by the two numbers above, returns the change,
  unless the item asks for a plain one. Give the two numbers, and leave the remedy to the builder.
- A difference from the project's design or from a neighbour of the same kind is a note of the product
  check. The review holds the change to the project's design document, as `review.md` says.
- A default to refuse, and taste beyond what the item and the project's design state, are always notes.
