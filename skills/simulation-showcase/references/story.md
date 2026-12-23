# Story

The simulation is one short story about one person. Write it before you capture or build anything.

Contents: [Four beats](#four-beats) · [Story table](#story-table) · [Example](#example) · [Shorten the capture](#shorten-the-capture) · [Words around the stage](#words-around-the-stage)

## Four beats

| Beat | The visitor sees | Common mistake |
|---|---|---|
| `problem` | Someone doing normal work, then the exact failure: the error, the wrong value, the clash | Starting with the product, or describing the pain in prose instead of showing it |
| `start` | The product arriving: the install command and its result, the sign-up, the key, the added package | Hiding setup work that every user has to do |
| `use` | The product doing its job on the data from `problem` | Touring features. Show only what this problem needs |
| `solved` | The action from `problem` again, and it works, or is caught in time and the person gets there another way | Ending on the product's own success message instead of the user's result |

Name one person, one project and one data set, and keep them in all four beats. Use reserved example values: `example.com` or `.example` domains, invented names, no real customer. Never show a value shaped like a real key or token, not even a fake one; write `<your key>` or `••••`.

Check the story for consequences, not only for order. A thing done wrong in `problem` often leaves something behind (a commit with the wrong email, a row saved twice) that `use` or `solved` must repair on stage. A real run shows this; a story written from memory hides it.

## Story table

Fill this in the chat, not in the site folder:

```text
SIMULATION STORY
Person and problem: <who, doing what, and what goes wrong>
Surface: <terminal | app | api | code | mixed>     Mode: <log | scenes>
Headline: <the outcome, 10 words or fewer>

Beat     | On stage                         | Step title | Source
problem  | <action, then the failure>       | <2-4 words> | <capture file or document>
start    | <get the product>                | <2-4 words> | <...>
use      | <what the product does>          | <2-4 words> | <...>
solved   | <the first action again, works>  | <2-4 words> | <...>
```

## Example

An API product that checks addresses:

```text
Person and problem: Ana ships an order to "10 Dwoning St"; the carrier returns the parcel.
Surface: mixed (app screen, then API)     Mode: scenes
Headline: Catch the wrong address before the parcel leaves

problem  | Order form accepts "10 Dwoning St"; tracking says Returned to sender | Parcel comes back | capture: shop-before.txt
start    | npm install, one line with the key                                   | Add the client    | README, Install
use      | POST /check returns the corrected street                             | Check the address | capture: check.json
solved   | The same order form suggests "10 Downing St"; tracking says Delivered | Parcel arrives    | capture: shop-after.txt
```

## Shorten the capture

A visitor gives the page less than a minute. Aim for 25 to 45 seconds and never pass 60; `check_browser.mjs` prints the length and where each step starts.

- Cut repeated questions, progress bars, version noise and paths. Put one `cut` line where something is missing: `… same questions for the second account`.
- Keep every line you show as the product printed it. Do not merge two lines, correct a typo or improve a message. If the product's wording is bad, tell the user.
- Keep every action the user must take. Cutting an action makes the product look easier than it is.
- Keep errors whole: they are what people search for.

## Words around the stage

- **Headline:** the outcome or the end of the problem, in the visitor's words. No product name needed.
- **Step titles:** what happens, 2 to 4 words, readable as a story on their own: *Push is refused*, *Install gas*, *Give each account a folder*, *Push works*.
- **Step texts:** one sentence with what the stage cannot show: why it fails, what the product costs, what changed.
- **Action:** the install command with a copy button, or one link that says what happens next (*Create a board*). Under a command, one plain link to the step after it is allowed. Nothing else competes with it.
- Plain words. No "seamless", "powerful", "supercharge", no exclamation marks, no rhetorical question. Cut a sentence that a competitor could use unchanged.
