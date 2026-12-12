# Kintsugi (middleware)

Kintsugi is a small "self-healing" layer for browser automation. When a web page
changes the `id` of an element, a normal Playwright script crashes because the
selector it was written with no longer exists. Kintsugi catches that crash, finds
the element that most likely replaced the old one, updates the script, and runs
it again.

This repository contains only the `middleware/` part of the project:

- `middleware/wrapper.py` - runs the script, catches the crash, and tries the
  healing layers in order.
- `middleware/layer1.py` - the fast, exact-match layer.
- `middleware/layer2.py` - the semantic similarity layer.
- `middleware/testware/script.py` - the demo automation script.
- `middleware/testware/test_web/` - the demo pages.
- `middleware/testware/test_json/` - before/after snapshots used by the layers.

## The demo script

`middleware/testware/script.py` uses Playwright to apply for a job on the demo
site. It:

1. Opens the job board (`test.html`) and clicks the first job card.
2. Fills in first name, last name, and email on the application form.
3. Clicks the submit button.
4. Reads the reference code from the confirmation page.

On the demo site the submit button was renamed from `#submit-application` to
`#submit-profile-v2`. The script still says `#submit-application`, so it crashes
on step 3. That crash is what the healing flow reacts to.

## Layer 1: brute force

`middleware/layer1.py` is the first and cheapest check. It does not use any
machine learning. For every element on the current page it asks:

- Does this element have exactly the same `id` as the old one? If yes, use it.
- If not, does it have the same tag and the same visible text? If yes, use it.

Layer 1 works well when the page only moved things around. If the element was
renamed or its text changed, Layer 1 finds nothing and the wrapper moves on to
Layer 2.

## Layer 2: semantic matching

`middleware/layer2.py` handles changes that Layer 1 cannot. It builds a short
text description of the old element from its tag, visible text, aria label,
placeholder, id, and role. It does the same for every candidate on the current
page.

Each description is converted into a vector (an embedding) using the
`sentence-transformers` model `all-MiniLM-L6-v2`. The layer then compares the old
vector with every candidate vector using cosine similarity and returns the
closest candidate.

Because it compares meaning rather than exact strings, it can recognise that a
button labelled "Continue to Next Step" with id `submit-application` is probably
the same button as one labelled "Confirm & Apply" with id `submit-profile-v2`.

## The healing flow

1. `wrapper.py` runs `script.py`.
2. The script crashes and the traceback shows the broken selector, for example
   `await page.click("#submit-application")`.
3. Layer 1 tries to find an exact or tag+text match. If it fails, Layer 2
   compares the old element with the current elements semantically.
4. The best match is reported with a score. If a match is found, the wrapper
   replaces the old selector in `script.py` with the new one and reruns the
   script.
5. If the rerun finishes without crashing, the script has been healed. If
   nothing is found, the wrapper reports that all layers failed.

For the demo, Layer 1 fails and Layer 2 matches `#submit-application` to
`#submit-profile-v2`, so the rerun completes and prints the reference code.

## Running it

From the repository root:

```bash
# serve the demo pages on port 5500 (the script expects this URL)
python3 -m http.server 5500 --bind 127.0.0.1

# in another terminal
python -m middleware.wrapper
```

Dependencies are listed in `requirements.txt` (Playwright, numpy, and
sentence-transformers). The first run of Layer 2 downloads the
`all-MiniLM-L6-v2` model unless it is already cached.

Note: the wrapper edits `middleware/testware/script.py` when it heals it. Restore
the original selector with `git checkout -- middleware/testware/script.py` if you
want to run the demo again from the broken state.
