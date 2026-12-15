# Quizroom

A local-first live quiz host. One machine opens a room, everybody else joins from their own
phone with a six character code, and the scoring, the timer and the leaderboard all run on the
host machine. No accounts, no cloud, no tracking, no API keys.

![stack](https://img.shields.io/badge/stack-Flask%20%2B%20SQLite%20%2B%20vanilla%20JS-2f81f7)
![tests](https://img.shields.io/badge/tests-33%20passing-3fb950)
![license](https://img.shields.io/badge/license-MIT-f5a524)

## What it does

- **Host a room in seconds.** Pick one of six built in question packs, a mixed bag drawn from all
  of them, or paste your own questions. Set the seconds per question and the base points.
- **Join from any device.** Players open the join link, type a code and a name, and their phone
  becomes the game controller. Nothing to install.
- **Server-authoritative scoring.** The correct answer never leaves the server while a question
  is open, so nobody can read it out of the network or cheat with dev tools. Only the first answer
  from a player counts. Points are held back until the question closes, so even the score and the
  per player breakdown stay dark until the reveal. The results endpoint and both exports redact
  the answer of every question that has not been revealed yet.
- **Speed weighted points.** A correct answer is worth the base points scaled by how much time was
  left, consecutive correct answers add a streak bonus, and the fastest correct answer of a
  question earns a first blood bonus.
- **Live leaderboard.** Every phone polls the room state once a second, so the standings and the
  per choice tally update while the quiz runs.
- **Results you can keep.** A final standings table, a per question breakdown showing how many
  people chose each answer, a players CSV, a questions CSV and a Markdown recap.
- **Play again.** One button resets the scores, reshuffles the choices and sends the room back to
  the lobby for a rematch.

## Why it exists

Running a quiz for a class, a team meeting, a party or a training session usually means one of
three things: a paid quiz service with accounts and a link, a shared document that everyone edits
at once, or a phone passed around the room. All three are awkward. Quizroom is a small server you
start yourself: the host keeps control of the pacing, the scoring is computed in one place, and the
data never leaves the machine.

## Quick start

```bash
git clone https://github.com/jackson9413/quizroom-forge.git
cd quizroom-forge
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m quizroom serve --host 0.0.0.0 --port 5000
```

Open `http://localhost:5000/host` on the machine that will host the quiz, create a
room, and share the join link or the room code with the players. Everyone else opens
`http://<your-machine-ip>:5000/r/ABCD12` on their phone.

On a laptop on the same wifi, find your address with `ipconfig getifaddr en0` (macOS) or
`hostname -I` (Linux) and hand that address to the room.

## The three commands

```bash
python3 -m quizroom serve            # start the web server
python3 -m quizroom packs            # list the built in question packs
python3 -m quizroom demo             # play a simulated quiz end to end and print the result
```

Every command accepts `--db path/to/file.sqlite3` to point at a specific database. The
environment variable `QUIZROOM_DB` does the same thing.

## How a session runs

1. **Create a room.** The host picks a pack, a duration per question and the base points.
2. **Players join.** The room sits in the lobby with the player list. The host starts the quiz when
   everyone is in.
3. **Question open.** The question and the choices are pushed to every phone, the countdown runs
   from the server deadline, and answers are locked the moment they arrive.
4. **Question closed.** The host closes the question, the correct answer and the explanation are
   revealed, the tally shows how many people chose each option, and the leaderboard moves.
5. **Results.** The host ends the quiz or runs out of questions, and the standings, the breakdown
   and the exports are ready.

If the host closes a laptop mid quiz, the room keeps working: any client polling the state will
close an expired question and award the first blood bonus, so the quiz can still be finished.

## Scoring

| Rule | Points |
| --- | --- |
| Correct answer | base points scaled between 40 and 100 percent by the time left |
| Streak | +50 for each consecutive correct answer, capped at five in a row |
| First blood | +100 for the fastest correct answer of a question |
| Wrong answer | 0 points, and the streak resets |

A question with 20 seconds and 1000 base points is worth 1000 points answered instantly, 700 points
half way through and 400 points with no time left. The host sets the base points and the duration
when the room is created.

## Writing your own questions

Paste one question per block into the custom question box on the host page:

```text
Q: What is the capital of Australia?
- Sydney
- Melbourne
- Canberra
- Perth
Answer: 3
Explain: Canberra was built as a compromise between Sydney and Melbourne.
```

The parser is forgiving. The `Q:` prefix is optional, choices may be introduced with a dash, a
bullet or a letter (`A)`), and the answer may be a number (`Answer: 3`), a letter
`Answer: C`) or the exact text of the right choice (`Answer: Canberra`). The
`Explain:` line is optional and is shown to everyone after the question is closed.

A worked example lives in `samples/custom-questions.txt`.

## The API

Everything the browser does is available as JSON, so the app can also be driven by a script or
embedded in something else.

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/rooms` | create a room, returns the code and the host token |
| GET | `/api/rooms/<code>` | full room state, including the private view of one player |
| POST | `/api/rooms/<code>/join` | join with a name, returns a player id and token |
| POST | `/api/rooms/<code>/start` | open the first question (host token) |
| POST | `/api/rooms/<code>/next` | close a question, or move to the next one (host token) |
| POST | `/api/rooms/<code>/answer` | submit one answer |
| POST | `/api/rooms/<code>/end` | finish the quiz (host token) |
| POST | `/api/rooms/<code>/reset` | clear the scores and reshuffle (host token) |
| GET | `/api/rooms/<code>/results` | standings and the per question breakdown, unrevealed answers redacted |
| GET | `/api/rooms/<code>/export.csv?kind=players` | the players CSV |
| GET | `/api/rooms/<code>/export.csv?kind=questions` | the questions CSV, unrevealed answers blank |
| GET | `/api/rooms/<code>/export.md` | Markdown recap, unrevealed answers withheld |
| GET | `/api/packs` | the built in packs |
| GET | `/api/health` | liveness check |

The host token is sent in the `X-Host-Token` header and is the only thing that protects the
host actions. Player tokens are sent in `X-Player-Token` and belong to one player only.

## Project layout

```text
quizroom-forge/
  quizroom/
    app.py        Flask routes and the room state machine
    engine.py     scoring, the question parser, shuffling and the standings
    packs.py      the six built in question packs
    db.py         SQLite schema and connection helpers
    cli.py        serve, packs and demo commands
    templates/    index, host console and phone client
    static/       style.css and app.js (no build step, no framework)
  tests/          37 unit and end to end tests
  samples/        a custom question file to paste into the host page
```

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

The suite covers the scoring maths, the parser, the shuffle, the standings, the room lifecycle,
the host token check, the one answer per player rule, the first blood bonus, the automatic close
of an expired question, the exports, the reset, and the guarantee that the answer of an open
question is not served by the state endpoint, the results endpoint or the exports.

## Design notes

- **The server owns the truth.** Timing, scoring and the state machine live in Python. The browser
  only renders what it is told, which is why a phone that loses signal for a second does not lose
  points.
- **Polling, not sockets.** One request per second per client is enough for a room of a few dozen
  people and it works on any network that allows plain HTTP, including the guest wifi in a
  conference room.
- **No third party calls.** There is no CDN, no font service and no analytics. The app runs with the
  machine offline from the internet.
- **One dependency.** Flask and the Python standard library, SQLite for storage. The front end is
  plain HTML, CSS and JavaScript with no build step.

## License

MIT. See LICENSE.
