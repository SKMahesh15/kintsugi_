# Kintsugi

- Records element details (id, tag, text) during passing test runs.
- When a selector breaks, finds the most likely replacement element.
- Updates the selector in the script and reruns the test.

## Layer 1

Matches the old element to a new one when:

- the id is the same, or
- the tag and the text are the same.

If nothing matches, it moves on to Layer 2.

## Layer 2

Compares the text of the old element with the text of every element on the page
and picks the closest match. It also gives a score so you can see how close the
match is.

## The script

`middleware/testware/script.py` opens the demo job page, clicks the first job,
fills in the form, clicks submit, and reads the reference code.

The demo page renamed the submit button from `#submit-application` to
`#submit-profile-v2`, so the script crashes at that step. Layer 1 finds nothing.
Layer 2 finds the new button. The script is updated and rerun, and the second run
finishes successfully.

## Run

```bash
# terminal 1: serve the demo pages
python3 -m http.server 5500 --bind 127.0.0.1

# terminal 2: run the wrapper
python -m middleware.wrapper
```
