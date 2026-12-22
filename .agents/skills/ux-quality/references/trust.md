# Trust: where premium actually lives

Good-looking screens are cheap now, so they no longer prove quality. People
decide a product is good from evidence: it told me what happened, I could undo
it, it caught me when something failed, screen 80 matched screen 1. Models
skip exactly this part, so do it on purpose.

## Three questions after every action

1. **What just happened?** Visible at the place of the action within 100 ms.
2. **Can I take it back?** Undo for anything reversible, for at least 5
   seconds; confirmation only for what cannot be undone, naming the thing
   ("Delete 14 photos").
3. **What next?** One obvious step, or a clear end.

| Wait | Show |
|---|---|
| under 100 ms | the result |
| up to 1 s | pressed or busy state on the control itself |
| 1 to 10 s | skeleton in the real layout; keep old content visible |
| longer | progress with steps, leave-and-come-back, cancel |

Prefer optimistic updates; on failure, put it back and say so.

## States: design each like the success screen

| State | It must |
|---|---|
| First use | show what this will look like when full, and one way to begin |
| Nothing found | repeat the query, suggest a fix, offer a way out |
| Loading | hold the layout still |
| Partial | work with no photo, no name, one item, 10,000 items, a 60-letter name |
| Error | say what happened, whether anything was lost, and the way forward, with a button for it |
| Offline | keep working on what is there, say what will sync |
| No permission | say who can grant it, or why it is needed |
| Success | confirm with the specifics ("Sat 14 June, 2 places"), then the next step |
| Limit reached | how many, of how many, when it resets, what still works |

## The worst moment is the best chance

Find the scariest failure in the product (payment stops halfway, recording
lost, printer dies mid-shift) and design that screen *first after* the signature:

- Lead with the user's worry, not the system's: "You were not charged."
- What is safe, what to do now, a person or path if that fails.
- Prefill the recovery: nothing is typed twice.
- Calm layout, plain words, no jokes about someone's money or data. A little
  charm is fine when nothing is at stake (offline page, 404).

**Break it on purpose** before calling it done: offline mid-flow, double
click, back button, refresh, expired session, empty and huge data, failed
request, 200% text.

## Words

- Buttons say the result: "Book 2 places", not "Submit". The same words on
  the button, the busy state and the confirmation.
- Errors: what happened + how to fix it. "That card was declined. Try another
  card or pay on the day." No codes first, no blame, no "Oops".
- Labels boring, facts specific. Real names, dates and numbers everywhere.

## Bringing people back, honestly

People return because the product is useful and remembers them. Use:

- **One visible measure of progress** that means something in real life.
  One beats twenty badges.
- **Progress that builds into something kept:** a history, a collection, a
  skill, a finished object. A missed day pauses it, never destroys it.
- **A next horizon after each finish,** offered, not forced. A real end
  ("Done for today") is a feature.
- **Small true surprises** on top of a predictable system: an early
  milestone, a detail in the drawing. Never random rewards as a hook.
- **Other people, by choice:** share with chosen friends, compare with your
  own past first. Private by default.

Never: random-reward loops, losing earned things as a threat, public shaming
for stopping, fake scarcity or proof, hidden cost, a cancel path harder than
sign-up, guilt copy. Test: would the user thank you if they saw how it works?

## Check with people, not opinions

You know too much about your own screen. Before release ask the owner to hand
it to about five people who have never seen it, give them one task, and stay
silent. Every hesitation is a finding. Write down the one number the design
should move; when real numbers disagree with taste, numbers win.
