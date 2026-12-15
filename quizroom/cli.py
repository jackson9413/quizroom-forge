"""Command line entry point for quizroom-forge."""

import argparse
import random

from . import db as dbmod
from . import packs as packmod
from .app import create_app


def _correct_index(database, code, qno):
    """Read the stored correct index of a question straight from SQLite."""
    conn = dbmod.connect(database)
    try:
        row = conn.execute(
            "SELECT correct_index FROM questions WHERE room_code = ? AND qno = ?", (code, qno)
        ).fetchone()
    finally:
        conn.close()
    return int(row["correct_index"]) if row else 0


def cmd_serve(args):
    """Run the web server."""
    app = create_app(args.db)
    print("quizroom-forge listening on http://" + args.host + ":" + str(args.port))
    print("host console:  http://" + args.host + ":" + str(args.port) + "/host")
    app.run(host=args.host, port=args.port, debug=args.debug, use_reloader=False)
    return 0


def cmd_packs(args):
    """Print the built in question packs."""
    for pack in packmod.list_packs():
        print(pack["key"].ljust(10), str(pack["count"]).rjust(3), pack["title"], "-", pack["blurb"])
    return 0


def cmd_demo(args):
    """Play a whole simulated quiz through the real API and print the result."""
    app = create_app(args.db)
    client = app.test_client()
    created = client.post(
        "/api/rooms",
        json={"title": "Simulated quiz", "host": "Demo host", "pack": args.pack, "duration": 15},
    ).get_json()
    if "code" not in created:
        print("could not create the room:", created)
        return 1
    code = created["code"]
    host_token = created["host_token"]
    headers = {"X-Host-Token": host_token}
    players = []
    for name in ["Ana", "Ben", "Cleo", "Dev", "Eli"]:
        joined = client.post("/api/rooms/" + code + "/join", json={"name": name}).get_json()
        if "player_id" in joined:
            players.append(joined)
    client.post("/api/rooms/" + code + "/start", headers=headers)
    state = client.get("/api/rooms/" + code).get_json()
    total = int(state.get("total_questions") or 0)
    rng = random.Random(11)
    for _ in range(total):
        state = client.get("/api/rooms/" + code).get_json()
        question = state.get("question")
        if not question:
            break
        correct = _correct_index(args.db, code, int(question["index"]))
        for player in players:
            if rng.random() < 0.7:
                choice = correct
            else:
                choice = rng.randrange(len(question["choices"]))
            client.post(
                "/api/rooms/" + code + "/answer",
                json={"player_id": player["player_id"], "token": player["token"], "choice": choice},
            )
        client.post("/api/rooms/" + code + "/next", headers=headers)
        client.post("/api/rooms/" + code + "/next", headers=headers)
    results = client.get("/api/rooms/" + code + "/results").get_json()
    print("")
    print("Room " + code + " - " + results["title"])
    print("")
    print("rank  player       score  correct  wrong  accuracy")
    for item in results["standings"]:
        print(
            str(item["rank"]).rjust(4),
            item["name"].ljust(12),
            str(item["score"]).rjust(6),
            str(item["correct"]).rjust(7),
            str(item["wrong"]).rjust(6),
            str(item["accuracy"]).rjust(8) + "%",
        )
    print("")
    for item in results["questions"]:
        print(
            "Q" + str(item["index"]),
            item["prompt"],
            "|",
            str(item["answered"]) + " answered,",
            str(item["correct"]) + " correct",
        )
    return 0


def main(argv=None):
    """Parse the command line and run the requested command."""
    parser = argparse.ArgumentParser(prog="quizroom", description="quizroom-forge, a local-first live quiz host")
    parser.add_argument("--db", default=None, help="path to the SQLite file")
    sub = parser.add_subparsers(dest="command")
    serve = sub.add_parser("serve", help="run the web server")
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument("--port", type=int, default=5000)
    serve.add_argument("--debug", action="store_true")
    serve.set_defaults(func=cmd_serve)
    packs = sub.add_parser("packs", help="list the built in question packs")
    packs.set_defaults(func=cmd_packs)
    demo = sub.add_parser("demo", help="play a simulated quiz end to end")
    demo.add_argument("--pack", default="general")
    demo.set_defaults(func=cmd_demo)
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    return args.func(args)
