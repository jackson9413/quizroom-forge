"""Flask application for quizroom-forge, a local-first live quiz host."""

import csv
import io
import json

from flask import (
    Flask,
    Response,
    current_app,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from . import db as dbmod
from . import engine
from . import packs as packmod


def get_db():
    """Return the request scoped SQLite connection."""
    if "db" not in g:
        g.db = dbmod.connect(current_app.config["QUIZROOM_DB"])
    return g.db


def _clean(value):
    """Collapse whitespace in a value."""
    return " ".join(str(value or "").split())


def _int(value, fallback=0):
    """Best effort integer conversion."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _flag(value, fallback=False):
    """Best effort boolean conversion."""
    if value is None:
        return fallback
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    return fallback


def _room(conn, code):
    """Fetch a room row by code."""
    return conn.execute("SELECT * FROM rooms WHERE code = ?", (str(code or "").upper(),)).fetchone()


def _unique_code(conn):
    """Allocate a room code that is not in use."""
    for _ in range(40):
        code = engine.make_code()
        taken = conn.execute("SELECT 1 FROM rooms WHERE code = ?", (code,)).fetchone()
        if not taken:
            return code
    raise RuntimeError("could not allocate a room code")


def _choices(question):
    """Decode the stored choice list of a question."""
    return json.loads(question["choices"])


def _tally(conn, qid, count):
    """Count the answers given for each choice of a question."""
    counts = [0] * count
    rows = conn.execute("SELECT choice_index FROM answers WHERE qid = ?", (qid,)).fetchall()
    for row in rows:
        index = int(row["choice_index"])
        if 0 <= index < count:
            counts[index] += 1
    return counts


def _player_view(conn, room, player_id):
    """The private view of one player inside a room."""
    row = conn.execute(
        "SELECT * FROM players WHERE id = ? AND room_code = ?", (player_id, room["code"])
    ).fetchone()
    if row is None:
        return None
    view = {
        "id": row["id"],
        "name": row["name"],
        "score": row["score"],
        "streak": row["streak"],
        "best_streak": row["best_streak"],
        "correct": row["correct"],
        "wrong": row["wrong"],
        "answered": False,
        "choice": None,
        "points": 0,
    }
    if room["current_qid"]:
        answer = conn.execute(
            "SELECT * FROM answers WHERE room_code = ? AND qid = ? AND player_id = ?",
            (room["code"], room["current_qid"], player_id),
        ).fetchone()
        if answer is not None:
            view["answered"] = True
            view["choice"] = int(answer["choice_index"])
            if room["status"] != "question":
                view["points"] = int(answer["points"]) + int(answer["bonus"])
    return view


def _standings(conn, room):
    """The final table, safe to show to anybody."""
    players = conn.execute(
        "SELECT * FROM players WHERE room_code = ? ORDER BY id", (room["code"],)
    ).fetchall()
    return {
        "title": room["title"],
        "code": room["code"],
        "round": int(room["round_no"]),
        "standings": engine.build_standings(players),
    }


def _revealed_qno(conn, room):
    """The number of the last question the room has already answered.

    A question is only revealed once it has been closed, so the answer of an
    open question never leaves the server.  While the quiz is running the
    number is the one before the question that is open right now.
    """
    if not room["current_qid"]:
        return 0
    row = conn.execute(
        "SELECT qno FROM questions WHERE id = ?", (room["current_qid"],)
    ).fetchone()
    if row is None:
        return 0
    current = int(row["qno"])
    if room["status"] == "question":
        return current - 1
    return current


def _results(conn, room):
    """Standings plus a per question breakdown for the results screen.

    The correct answer of a question is only ever included once that question
    has been closed, so the key of an open question stays on the server.
    """
    revealed_upto = _revealed_qno(conn, room)
    questions = conn.execute(
        "SELECT * FROM questions WHERE room_code = ? ORDER BY qno", (room["code"],)
    ).fetchall()
    breakdown = []
    for question in questions:
        choices = _choices(question)
        counts = _tally(conn, question["id"], len(choices))
        correct_index = int(question["correct_index"])
        revealed = int(question["qno"]) <= revealed_upto
        item = {
            "index": int(question["qno"]),
            "prompt": question["prompt"],
            "revealed": revealed,
            "answered": 0,
            "correct": 0,
            "distribution": [],
            "correct_index": None,
            "correct_text": "",
            "explanation": "",
        }
        if revealed:
            item["answered"] = sum(counts)
            item["correct"] = counts[correct_index] if correct_index < len(counts) else 0
            item["distribution"] = counts
            item["correct_index"] = correct_index
            item["correct_text"] = choices[correct_index] if correct_index < len(choices) else ""
            item["explanation"] = question["explanation"]
        breakdown.append(item)
    payload = _standings(conn, room)
    payload["questions"] = breakdown
    return payload


def _state(conn, room, viewer):
    """Build the full room state sent to every client."""
    code = room["code"]
    questions = conn.execute(
        "SELECT * FROM questions WHERE room_code = ? ORDER BY qno", (code,)
    ).fetchall()
    players = conn.execute(
        "SELECT * FROM players WHERE room_code = ? ORDER BY id", (code,)
    ).fetchall()
    payload = {
        "code": code,
        "title": room["title"],
        "host_name": room["host_name"],
        "status": room["status"],
        "round": int(room["round_no"]),
        "duration_ms": int(room["duration_ms"]),
        "base_points": int(room["base_points"]),
        "total_questions": len(questions),
        "players": [
            {
                "id": int(player["id"]),
                "name": player["name"],
                "score": int(player["score"]),
                "streak": int(player["streak"]),
                "best_streak": int(player["best_streak"]),
                "correct": int(player["correct"]),
                "wrong": int(player["wrong"]),
            }
            for player in players
        ],
        "leaderboard": engine.build_standings(players),
        "question": None,
        "tally": None,
        "results": None,
        "remaining_ms": 0,
        "server_time_ms": engine.now_ms(),
        "scoring": engine.scoring_summary(),
    }
    current = None
    if room["current_qid"]:
        current = conn.execute(
            "SELECT * FROM questions WHERE id = ?", (room["current_qid"],)
        ).fetchone()
    if current is not None:
        choices = _choices(current)
        item = {
            "index": int(current["qno"]),
            "total": len(questions),
            "prompt": current["prompt"],
            "choices": [
                {"index": position, "text": text}
                for position, text in enumerate(choices)
            ],
        }
        if room["status"] == "feedback":
            item["correct_index"] = int(current["correct_index"])
            item["explanation"] = current["explanation"]
            payload["tally"] = _tally(conn, current["id"], len(choices))
        payload["question"] = item
    if room["status"] == "question" and room["deadline_ms"]:
        payload["remaining_ms"] = max(0, int(room["deadline_ms"]) - engine.now_ms())
    if room["status"] == "results":
        payload["results"] = _results(conn, room)
    if viewer.get("player_id"):
        payload["me"] = _player_view(conn, room, int(viewer["player_id"]))
    return payload


def _viewer():
    """Read the viewer identity from the query string or request headers."""
    body = request.get_json(silent=True) or {}
    player_id = _int(
        request.args.get("player_id") or request.headers.get("X-Player-Id") or body.get("player_id"),
        0,
    )
    player_token = (
        request.args.get("player_token")
        or request.headers.get("X-Player-Token")
        or body.get("token")
        or ""
    )
    host_token = (
        request.headers.get("X-Host-Token")
        or request.args.get("host_token")
        or body.get("host_token")
        or ""
    )
    return {"player_id": player_id, "player_token": player_token, "host_token": host_token}


def _require_host(conn, code):
    """Return (room, error) and reject the request without a valid host token."""
    room = _room(conn, code)
    if room is None:
        return None, (jsonify({"error": "no such room"}), 404)
    body = request.get_json(silent=True) or {}
    token = request.headers.get("X-Host-Token") or body.get("host_token") or request.args.get("host_token")
    if not token or token != room["host_token"]:
        return None, (jsonify({"error": "host token required"}), 403)
    return room, None


def _start_question(conn, room, qno):
    """Open the next question of a room."""
    question = conn.execute(
        "SELECT * FROM questions WHERE room_code = ? AND qno = ?", (room["code"], qno)
    ).fetchone()
    if question is None:
        return None
    now = engine.now_ms()
    deadline = now + int(room["duration_ms"])
    conn.execute(
        "UPDATE rooms SET status = ?, current_qid = ?, started_ms = ?, deadline_ms = ?, updated_ms = ? WHERE code = ?",
        ("question", question["id"], now, deadline, now, room["code"]),
    )
    conn.commit()
    return _room(conn, room["code"])


def _apply_scores(conn, room, qid):
    """Move the points of a closed question onto the players.

    The points are only applied once the question closes, so nothing about
    the open question reaches a phone before the reveal.
    """
    rows = conn.execute(
        "SELECT * FROM answers WHERE room_code = ? AND qid = ? ORDER BY id",
        (room["code"], qid),
    ).fetchall()
    for row in rows:
        player = conn.execute(
            "SELECT * FROM players WHERE id = ?", (row["player_id"],)
        ).fetchone()
        if player is None:
            continue
        correct = int(row["correct"])
        streak_after = int(player["streak"]) + 1 if correct else 0
        conn.execute(
            "UPDATE players SET score = score + ?, streak = ?, best_streak = ?, correct = correct + ?, wrong = wrong + ? WHERE id = ?",
            (
                int(row["points"]),
                streak_after,
                max(int(player["best_streak"]), streak_after),
                1 if correct else 0,
                0 if correct else 1,
                row["player_id"],
            ),
        )
    fastest = conn.execute(
        "SELECT * FROM answers WHERE room_code = ? AND qid = ? AND correct = 1 AND bonus = 0 "
        "ORDER BY ms_taken ASC, id ASC LIMIT 1",
        (room["code"], qid),
    ).fetchone()
    if fastest is not None:
        conn.execute(
            "UPDATE answers SET bonus = ? WHERE id = ?",
            (engine.FIRST_BLOOD_BONUS, fastest["id"]),
        )
        conn.execute(
            "UPDATE players SET score = score + ? WHERE id = ?",
            (engine.FIRST_BLOOD_BONUS, fastest["player_id"]),
        )


def _finalize_question(conn, room):
    """Close a question, apply its scores and show the answer."""
    qid = room["current_qid"]
    if not qid:
        return room
    claimed = conn.execute(
        "UPDATE rooms SET status = ?, updated_ms = ? WHERE code = ? AND status = ?",
        ("feedback", engine.now_ms(), room["code"], "question"),
    ).rowcount
    if claimed:
        _apply_scores(conn, room, qid)
    conn.commit()
    return _room(conn, room["code"])


def create_app(database=None):
    """Build the Flask application."""
    app = Flask(__name__)
    app.config["QUIZROOM_DB"] = database or dbmod.db_path()
    dbmod.init_db(app.config["QUIZROOM_DB"])

    @app.teardown_appcontext
    def close_db(exception=None):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.get("/")
    def index():
        return render_template("index.html", packs=packmod.list_packs())

    @app.get("/host")
    def host_page():
        return render_template("host.html", packs=packmod.list_packs())

    @app.get("/play")
    def play_page():
        return render_template("play.html")

    @app.get("/r/<code>")
    def room_link(code):
        conn = get_db()
        room = _room(conn, code)
        if room is None:
            return redirect(url_for("index"))
        return redirect("/play?code=" + room["code"])

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "service": "quizroom-forge", "time_ms": engine.now_ms()})

    @app.get("/api/packs")
    def api_packs():
        return jsonify({"packs": packmod.list_packs()})

    @app.post("/api/rooms")
    def create_room():
        body = request.get_json(silent=True) or {}
        conn = get_db()
        title = _clean(body.get("title")) or "Quiz Night"
        host_name = _clean(body.get("host")) or "Host"
        pack = _clean(body.get("pack")) or "general"
        duration = max(10, min(120, _int(body.get("duration"), 20)))
        base_points = max(100, min(5000, _int(body.get("base_points"), 1000)))
        shuffle = _flag(body.get("shuffle"), True)
        allow_late_join = _flag(body.get("allow_late_join"), False)
        count = max(3, min(40, _int(body.get("count"), 20)))
        if pack == "custom":
            items = engine.parse_custom_questions(body.get("questions"))
            if not items:
                return jsonify({
                    "error": "no valid questions found",
                    "hint": "use Q: prompt, one - choice per line, then Answer: 1 and optional Explain: text",
                }), 400
        elif pack == "mixed":
            items = packmod.mixed(count)
        else:
            items = packmod.get_pack(pack)
            if not items:
                return jsonify({"error": "unknown question pack"}), 400
        prepared = engine.prepare_questions(items, shuffle=shuffle)
        code = _unique_code(conn)
        host_token = engine.make_token()
        now = engine.now_ms()
        conn.execute(
            "INSERT INTO rooms (code, title, host_name, host_token, pack, status, round_no, duration_ms, base_points, speed_bonus, shuffle, allow_late_join, created_ms, updated_ms) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                code, title, host_name, host_token, pack, "lobby", 1,
                duration * 1000, base_points, 1, 1 if shuffle else 0,
                1 if allow_late_join else 0, now, now,
            ),
        )
        for index, item in enumerate(prepared, start=1):
            conn.execute(
                "INSERT INTO questions (room_code, qno, prompt, choices, correct_index, explanation, points) VALUES (?,?,?,?,?,?,?)",
                (code, index, item["prompt"], json.dumps(item["choices"]), item["correct_index"], item["explanation"], base_points),
            )
        conn.commit()
        return jsonify({
            "ok": True,
            "code": code,
            "host_token": host_token,
            "title": title,
            "total_questions": len(prepared),
            "join_path": "/r/" + code,
        })

    @app.get("/api/rooms/<code>")
    def room_state(code):
        conn = get_db()
        room = _room(conn, code)
        if room is None:
            return jsonify({"error": "no such room"}), 404
        if room["status"] == "question" and room["deadline_ms"] and engine.now_ms() >= int(room["deadline_ms"]):
            room = _finalize_question(conn, room)
        viewer = _viewer()
        if viewer.get("player_id") and viewer.get("player_token"):
            player = conn.execute(
                "SELECT * FROM players WHERE id = ? AND room_code = ?",
                (int(viewer["player_id"]), room["code"]),
            ).fetchone()
            if player is None or player["token"] != viewer["player_token"]:
                viewer = {"player_id": 0, "player_token": "", "host_token": viewer.get("host_token", "")}
        payload = _state(conn, room, viewer)
        payload["host_token_ok"] = bool(viewer.get("host_token")) and viewer["host_token"] == room["host_token"]
        return jsonify(payload)

    @app.post("/api/rooms/<code>/join")
    def join_room(code):
        body = request.get_json(silent=True) or {}
        conn = get_db()
        room = _room(conn, code)
        if room is None:
            return jsonify({"error": "no such room"}), 404
        name = _clean(body.get("name"))[:24]
        if not name:
            return jsonify({"error": "a name is required"}), 400
        if room["status"] != "lobby" and not room["allow_late_join"]:
            return jsonify({"error": "the quiz has already started"}), 409
        taken = conn.execute(
            "SELECT 1 FROM players WHERE room_code = ? AND lower(name) = lower(?)",
            (room["code"], name),
        ).fetchone()
        if taken is not None:
            return jsonify({"error": "that name is taken in this room"}), 409
        token = engine.make_token()
        cursor = conn.execute(
            "INSERT INTO players (room_code, name, token, joined_ms) VALUES (?,?,?,?)",
            (room["code"], name, token, engine.now_ms()),
        )
        conn.commit()
        return jsonify({
            "ok": True,
            "player_id": int(cursor.lastrowid),
            "token": token,
            "name": name,
            "code": room["code"],
        })

    @app.post("/api/rooms/<code>/start")
    def start_room(code):
        conn = get_db()
        room, error = _require_host(conn, code)
        if error:
            return error
        if room["status"] != "lobby":
            return jsonify({"error": "the quiz is not in the lobby"}), 409
        room = _start_question(conn, room, 1)
        return jsonify({"ok": True, "status": room["status"]})

    @app.post("/api/rooms/<code>/next")
    def next_step(code):
        conn = get_db()
        room, error = _require_host(conn, code)
        if error:
            return error
        status = room["status"]
        if status == "lobby":
            room = _start_question(conn, room, 1)
        elif status == "question":
            room = _finalize_question(conn, room)
        elif status == "feedback":
            total = conn.execute(
                "SELECT COUNT(*) AS total FROM questions WHERE room_code = ?", (room["code"],)
            ).fetchone()["total"]
            current = conn.execute(
                "SELECT qno FROM questions WHERE id = ?", (room["current_qid"],)
            ).fetchone()
            if current and int(current["qno"]) < int(total):
                room = _start_question(conn, room, int(current["qno"]) + 1)
            else:
                conn.execute(
                    "UPDATE rooms SET status = ?, updated_ms = ? WHERE code = ?",
                    ("results", engine.now_ms(), room["code"]),
                )
                conn.commit()
                room = _room(conn, room["code"])
        else:
            return jsonify({"error": "the quiz is already finished"}), 409
        return jsonify({"ok": True, "status": room["status"]})

    @app.post("/api/rooms/<code>/answer")
    def answer(code):
        body = request.get_json(silent=True) or {}
        conn = get_db()
        room = _room(conn, code)
        if room is None:
            return jsonify({"error": "no such room"}), 404
        player_id = _int(body.get("player_id"), 0)
        token = str(body.get("token") or "")
        choice = _int(body.get("choice"), -1)
        player = conn.execute(
            "SELECT * FROM players WHERE id = ? AND room_code = ?", (player_id, room["code"])
        ).fetchone()
        if player is None or player["token"] != token:
            return jsonify({"error": "unknown player"}), 403
        if room["status"] != "question":
            return jsonify({"error": "no question is open right now"}), 409
        question = conn.execute(
            "SELECT * FROM questions WHERE id = ?", (room["current_qid"],)
        ).fetchone()
        if question is None:
            return jsonify({"error": "no question is open right now"}), 409
        choices = _choices(question)
        if choice < 0 or choice >= len(choices):
            return jsonify({"error": "that is not one of the choices"}), 400
        existing = conn.execute(
            "SELECT * FROM answers WHERE room_code = ? AND qid = ? AND player_id = ?",
            (room["code"], question["id"], player_id),
        ).fetchone()
        if existing is not None:
            return jsonify({"ok": True, "locked": True})
        now = engine.now_ms()
        deadline = int(room["deadline_ms"] or 0)
        if deadline and now > deadline:
            return jsonify({"error": "time is up for this question"}), 409
        started = int(room["started_ms"] or now)
        duration = int(room["duration_ms"])
        ms_taken = max(0, min(now - started, duration))
        is_correct = 1 if choice == int(question["correct_index"]) else 0
        streak_after = int(player["streak"]) + 1 if is_correct else 0
        points, _bonus = engine.score_answer(
            bool(is_correct), ms_taken, duration, int(room["base_points"]), streak_after
        )
        conn.execute(
            "INSERT INTO answers (room_code, qid, player_id, choice_index, correct, ms_taken, points, bonus, answered_ms) VALUES (?,?,?,?,?,?,?,?,?)",
            (room["code"], question["id"], player_id, choice, is_correct, ms_taken, points, 0, now),
        )
        conn.commit()
        return jsonify({"ok": True, "locked": True})

    @app.post("/api/rooms/<code>/end")
    def end_room(code):
        conn = get_db()
        room, error = _require_host(conn, code)
        if error:
            return error
        if room["status"] == "question":
            room = _finalize_question(conn, room)
        conn.execute(
            "UPDATE rooms SET status = ?, updated_ms = ? WHERE code = ?",
            ("results", engine.now_ms(), room["code"]),
        )
        conn.commit()
        return jsonify({"ok": True, "status": "results"})

    @app.post("/api/rooms/<code>/reset")
    def reset_room(code):
        conn = get_db()
        room, error = _require_host(conn, code)
        if error:
            return error
        conn.execute("DELETE FROM answers WHERE room_code = ?", (room["code"],))
        conn.execute(
            "UPDATE players SET score = 0, streak = 0, best_streak = 0, correct = 0, wrong = 0 WHERE room_code = ?",
            (room["code"],),
        )
        questions = conn.execute(
            "SELECT * FROM questions WHERE room_code = ? ORDER BY qno", (room["code"],)
        ).fetchall()
        for question in questions:
            prepared = engine.prepare_questions(
                [
                    {
                        "prompt": question["prompt"],
                        "choices": _choices(question),
                        "correct_index": int(question["correct_index"]),
                        "explanation": question["explanation"],
                    }
                ],
                shuffle=bool(room["shuffle"]),
            )
            item = prepared[0]
            conn.execute(
                "UPDATE questions SET choices = ?, correct_index = ? WHERE id = ?",
                (json.dumps(item["choices"]), item["correct_index"], question["id"]),
            )
        conn.execute(
            "UPDATE rooms SET status = ?, current_qid = NULL, started_ms = NULL, deadline_ms = NULL, round_no = round_no + 1, updated_ms = ? WHERE code = ?",
            ("lobby", engine.now_ms(), room["code"]),
        )
        conn.commit()
        return jsonify({"ok": True, "round": int(room["round_no"]) + 1})

    @app.get("/api/rooms/<code>/results")
    def room_results(code):
        conn = get_db()
        room = _room(conn, code)
        if room is None:
            return jsonify({"error": "no such room"}), 404
        return jsonify(_results(conn, room))

    @app.get("/api/rooms/<code>/export.csv")
    def export_csv(code):
        conn = get_db()
        room = _room(conn, code)
        if room is None:
            return jsonify({"error": "no such room"}), 404
        kind = request.args.get("kind", "players")
        results = _results(conn, room)
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        if kind == "questions":
            writer.writerow(["question", "prompt", "correct_answer", "answered", "correct", "distribution"])
            for item in results["questions"]:
                writer.writerow([
                    item["index"],
                    item["prompt"],
                    item["correct_text"],
                    item["answered"],
                    item["correct"],
                    " | ".join(str(count) for count in item["distribution"]),
                ])
            suffix = "-questions.csv"
        else:
            writer.writerow(["rank", "name", "score", "correct", "wrong", "accuracy_percent", "best_streak"])
            for item in results["standings"]:
                writer.writerow([
                    item["rank"],
                    item["name"],
                    item["score"],
                    item["correct"],
                    item["wrong"],
                    item["accuracy"],
                    item["best_streak"],
                ])
            suffix = "-players.csv"
        filename = "quizroom-" + room["code"] + suffix
        return Response(
            buffer.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=" + filename},
        )

    @app.get("/api/rooms/<code>/export.md")
    def export_md(code):
        conn = get_db()
        room = _room(conn, code)
        if room is None:
            return jsonify({"error": "no such room"}), 404
        results = _results(conn, room)
        lines = []
        lines.append("# " + room["title"])
        lines.append("")
        lines.append("- Room code: " + room["code"])
        lines.append("- Round: " + str(room["round_no"]))
        lines.append("- Questions: " + str(len(results["questions"])))
        lines.append("")
        lines.append("## Final standings")
        lines.append("")
        lines.append("| Rank | Player | Score | Correct | Wrong | Accuracy |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for item in results["standings"]:
            lines.append(
                "| {rank} | {name} | {score} | {correct} | {wrong} | {accuracy}% |".format(**item)
            )
        lines.append("")
        lines.append("## Question breakdown")
        lines.append("")
        for item in results["questions"]:
            lines.append("")
            lines.append("### " + str(item["index"]) + ". " + item["prompt"])
            lines.append("")
            if item["revealed"]:
                lines.append("- Correct answer: " + item["correct_text"])
                lines.append("- Answered by " + str(item["answered"]) + " players, " + str(item["correct"]) + " correct")
                if item["explanation"]:
                    lines.append("- Note: " + item["explanation"])
            else:
                lines.append("- The answer to this question is still hidden")
        body = "\n".join(lines)
        filename = "quizroom-" + room["code"] + "-recap.md"
        return Response(
            body,
            mimetype="text/markdown",
            headers={"Content-Disposition": "attachment; filename=" + filename},
        )

    return app
