"""End to end tests for the quizroom web app."""

import csv
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from quizroom import db as dbmod
from quizroom.app import create_app


class RoomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp(prefix="quizroom-tests-")
        cls.database = os.path.join(cls.folder, "test.sqlite3")
        cls.app = create_app(cls.database)
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    def make_room(self, **extra):
        body = {"title": "Test quiz", "host": "Host", "pack": "general", "duration": 20}
        body.update(extra)
        response = self.client.post("/api/rooms", json=body)
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def join(self, code, name):
        response = self.client.post("/api/rooms/" + code + "/join", json={"name": name})
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def state(self, code):
        response = self.client.get("/api/rooms/" + code)
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def player_state(self, code, player):
        response = self.client.get(
            "/api/rooms/" + code,
            headers={
                "X-Player-Id": str(player["player_id"]),
                "X-Player-Token": player["token"],
            },
        )
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def correct_index(self, code, qno=1):
        conn = dbmod.connect(self.database)
        row = conn.execute(
            "SELECT correct_index FROM questions WHERE room_code = ? AND qno = ?", (code, qno)
        ).fetchone()
        conn.close()
        return int(row["correct_index"])

    def wrong_index(self, code, qno=1):
        correct = self.correct_index(code, qno)
        return 0 if correct != 0 else 1

    def start(self, room):
        headers = {"X-Host-Token": room["host_token"]}
        response = self.client.post("/api/rooms/" + room["code"] + "/start", headers=headers)
        self.assertEqual(response.status_code, 200)
        return headers

    def advance(self, room, headers):
        self.client.post("/api/rooms/" + room["code"] + "/next", headers=headers)

    def answer(self, room, player, choice):
        return self.client.post(
            "/api/rooms/" + room["code"] + "/answer",
            json={"player_id": player["player_id"], "token": player["token"], "choice": choice},
        )

    def test_creating_a_room_returns_a_code_and_the_questions(self):
        room = self.make_room()
        self.assertEqual(len(room["code"]), 6)
        self.assertTrue(room["host_token"])
        self.assertEqual(room["total_questions"], 8)

    def test_a_new_room_starts_in_the_lobby(self):
        room = self.make_room()
        state = self.state(room["code"])
        self.assertEqual(state["status"], "lobby")
        self.assertEqual(state["players"], [])

    def test_custom_questions_are_parsed(self):
        room = self.make_room(pack="custom", questions="Q: Pick one\n- a\n- b\nAnswer: 2")
        self.assertEqual(room["total_questions"], 1)

    def test_custom_questions_that_cannot_be_parsed_are_refused(self):
        response = self.client.post("/api/rooms", json={"pack": "custom", "questions": "hello"})
        self.assertEqual(response.status_code, 400)

    def test_joining_needs_a_name(self):
        room = self.make_room()
        response = self.client.post("/api/rooms/" + room["code"] + "/join", json={"name": "  "})
        self.assertEqual(response.status_code, 400)

    def test_a_name_can_only_be_used_once_in_a_room(self):
        room = self.make_room()
        self.join(room["code"], "Ann")
        response = self.client.post("/api/rooms/" + room["code"] + "/join", json={"name": "ann"})
        self.assertEqual(response.status_code, 409)

    def test_joining_after_the_start_is_refused(self):
        room = self.make_room()
        self.join(room["code"], "Ann")
        headers = self.start(room)
        response = self.client.post("/api/rooms/" + room["code"] + "/join", json={"name": "Bo"})
        self.assertEqual(response.status_code, 409)

    def test_the_host_token_is_required_to_start(self):
        room = self.make_room()
        response = self.client.post("/api/rooms/" + room["code"] + "/start")
        self.assertEqual(response.status_code, 403)

    def test_the_correct_answer_is_hidden_while_the_question_is_open(self):
        room = self.make_room()
        headers = self.start(room)
        state = self.state(room["code"])
        self.assertEqual(state["status"], "question")
        self.assertNotIn("correct_index", state["question"])

    def test_closing_the_question_reveals_the_answer(self):
        room = self.make_room()
        headers = self.start(room)
        self.advance(room, headers)
        state = self.state(room["code"])
        self.assertEqual(state["status"], "feedback")
        self.assertIn("correct_index", state["question"])

    def test_a_correct_answer_scores(self):
        room = self.make_room()
        player = self.join(room["code"], "Ann")
        headers = self.start(room)
        self.answer(room, player, self.correct_index(room["code"]))
        self.advance(room, headers)
        state = self.state(room["code"])
        self.assertEqual(len(state["leaderboard"]), 1)
        self.assertGreater(state["leaderboard"][0]["score"], 0)
        self.assertEqual(state["leaderboard"][0]["correct"], 1)

    def test_nothing_is_scored_while_the_question_is_open(self):
        room = self.make_room()
        player = self.join(room["code"], "Ann")
        self.start(room)
        self.answer(room, player, self.correct_index(room["code"]))
        state = self.state(room["code"])
        self.assertEqual(state["status"], "question")
        self.assertEqual(state["leaderboard"][0]["score"], 0)
        self.assertEqual(state["leaderboard"][0]["correct"], 0)
        mine = self.player_state(room["code"], player)
        self.assertEqual(mine["me"]["points"], 0)
        self.assertTrue(mine["me"]["answered"])

    def test_answering_twice_does_not_score_twice(self):
        room = self.make_room()
        player = self.join(room["code"], "Ann")
        headers = self.start(room)
        self.answer(room, player, self.correct_index(room["code"]))
        self.answer(room, player, self.wrong_index(room["code"]))
        self.advance(room, headers)
        state = self.state(room["code"])
        self.assertEqual(state["leaderboard"][0]["correct"], 1)
        self.assertEqual(state["leaderboard"][0]["wrong"], 0)
        single = self.make_room()
        other = self.join(single["code"], "Bo")
        single_headers = self.start(single)
        self.answer(single, other, self.correct_index(single["code"]))
        self.advance(single, single_headers)
        self.assertEqual(
            state["leaderboard"][0]["score"],
            self.state(single["code"])["leaderboard"][0]["score"],
        )

    def test_a_wrong_answer_breaks_the_streak(self):
        room = self.make_room()
        player = self.join(room["code"], "Ann")
        headers = self.start(room)
        self.answer(room, player, self.correct_index(room["code"]))
        self.advance(room, headers)
        self.advance(room, headers)
        self.assertEqual(self.state(room["code"])["status"], "question")
        self.answer(room, player, self.wrong_index(room["code"], 2))
        self.advance(room, headers)
        state = self.state(room["code"])
        self.assertEqual(state["leaderboard"][0]["wrong"], 1)
        self.assertEqual(state["leaderboard"][0]["streak"], 0)

    def test_an_unknown_player_token_is_refused(self):
        room = self.make_room()
        player = self.join(room["code"], "Ann")
        headers = self.start(room)
        response = self.client.post(
            "/api/rooms/" + room["code"] + "/answer",
            json={"player_id": player["player_id"], "token": "not-the-token", "choice": 0},
        )
        self.assertEqual(response.status_code, 403)

    def test_only_the_fastest_correct_answer_gets_the_first_blood_bonus(self):
        room = self.make_room()
        first = self.join(room["code"], "Ann")
        second = self.join(room["code"], "Bo")
        headers = self.start(room)
        choice = self.correct_index(room["code"])
        self.answer(room, first, choice)
        self.answer(room, second, choice)
        self.advance(room, headers)
        conn = dbmod.connect(self.database)
        rows = conn.execute("SELECT bonus FROM answers WHERE room_code = ?", (room["code"],)).fetchall()
        conn.close()
        bonuses = [int(row["bonus"]) for row in rows]
        self.assertEqual(len(bonuses), 2)
        self.assertEqual(sorted(bonuses), [0, 100])

    def test_the_first_blood_bonus_goes_to_the_fastest_correct_player(self):
        room = self.make_room()
        first = self.join(room["code"], "Ann")
        second = self.join(room["code"], "Bo")
        headers = self.start(room)
        choice = self.correct_index(room["code"])
        self.answer(room, first, choice)
        self.answer(room, second, choice)
        self.advance(room, headers)
        state = self.state(room["code"])
        board = {item["name"]: item for item in state["leaderboard"]}
        self.assertGreater(board["Ann"]["score"], board["Bo"]["score"])
        conn = dbmod.connect(self.database)
        rows = conn.execute(
            "SELECT player_id, bonus FROM answers WHERE room_code = ?", (room["code"],)
        ).fetchall()
        conn.close()
        winners = [row["player_id"] for row in rows if int(row["bonus"]) > 0]
        self.assertEqual(len(winners), 1)
        self.assertEqual(winners[0], first["player_id"])

    def test_a_question_closes_itself_when_the_time_is_up(self):
        room = self.make_room()
        headers = self.start(room)
        conn = dbmod.connect(self.database)
        conn.execute("UPDATE rooms SET deadline_ms = 1 WHERE code = ?", (room["code"],))
        conn.commit()
        conn.close()
        state = self.state(room["code"])
        self.assertEqual(state["status"], "feedback")

    def test_the_results_and_the_exports(self):
        room = self.make_room()
        player = self.join(room["code"], "Ann")
        headers = self.start(room)
        self.answer(room, player, self.correct_index(room["code"]))
        self.advance(room, headers)
        self.advance(room, headers)
        results = self.client.get("/api/rooms/" + room["code"] + "/results").get_json()
        self.assertEqual(len(results["standings"]), 1)
        self.assertEqual(len(results["questions"]), 8)
        csv_text = self.client.get("/api/rooms/" + room["code"] + "/export.csv?kind=players").get_data(as_text=True)
        self.assertIn("Ann", csv_text)
        self.assertIn("rank", csv_text)
        markdown = self.client.get("/api/rooms/" + room["code"] + "/export.md").get_data(as_text=True)
        self.assertIn("# Test quiz", markdown)
        self.assertIn("Final standings", markdown)

    def test_playing_again_clears_the_scores(self):
        room = self.make_room()
        player = self.join(room["code"], "Ann")
        headers = self.start(room)
        self.answer(room, player, self.correct_index(room["code"]))
        self.advance(room, headers)
        self.advance(room, headers)
        response = self.client.post("/api/rooms/" + room["code"] + "/reset", headers=headers)
        self.assertEqual(response.status_code, 200)
        state = self.state(room["code"])
        self.assertEqual(state["status"], "lobby")
        self.assertEqual(state["round"], 2)
        self.assertEqual(state["leaderboard"][0]["score"], 0)

    def test_the_answer_key_is_not_served_while_a_question_is_open(self):
        room = self.make_room()
        headers = self.start(room)
        correct = self.correct_index(room["code"])
        conn = dbmod.connect(self.database)
        row = conn.execute(
            "SELECT choices FROM questions WHERE room_code = ? AND qno = 1", (room["code"],)
        ).fetchone()
        conn.close()
        answer_text = json.loads(row["choices"])[correct]
        results = self.client.get("/api/rooms/" + room["code"] + "/results").get_json()
        for item in results["questions"]:
            self.assertFalse(item["revealed"])
            self.assertIsNone(item["correct_index"])
            self.assertEqual(item["correct_text"], "")
            self.assertEqual(item["explanation"], "")
            self.assertEqual(item["correct"], 0)
            self.assertEqual(item["answered"], 0)
            self.assertEqual(item["distribution"], [])
        markdown = self.client.get(
            "/api/rooms/" + room["code"] + "/export.md"
        ).get_data(as_text=True)
        self.assertNotIn("- Correct answer:", markdown)
        csv_text = self.client.get(
            "/api/rooms/" + room["code"] + "/export.csv?kind=questions"
        ).get_data(as_text=True)
        rows = list(csv.reader(csv_text.splitlines()))
        self.assertEqual(len(rows[0]), 6)
        for row in rows[1:]:
            self.assertEqual(row[2], "")
        state = self.state(room["code"])
        self.assertNotIn("correct_index", state["question"])
        self.assertNotIn("correct_index", json.dumps(state))

    def test_the_answer_key_is_served_once_the_question_is_closed(self):
        room = self.make_room()
        headers = self.start(room)
        self.advance(room, headers)
        results = self.client.get("/api/rooms/" + room["code"] + "/results").get_json()
        first = results["questions"][0]
        self.assertTrue(first["revealed"])
        self.assertIsNotNone(first["correct_index"])
        self.assertTrue(first["correct_text"])
        state = self.state(room["code"])
        self.assertIn("correct_index", state["question"])

    def test_the_future_questions_stay_hidden_during_the_quiz(self):
        room = self.make_room()
        headers = self.start(room)
        self.advance(room, headers)
        results = self.client.get("/api/rooms/" + room["code"] + "/results").get_json()
        self.assertTrue(results["questions"][0]["revealed"])
        for item in results["questions"][1:]:
            self.assertFalse(item["revealed"])
            self.assertIsNone(item["correct_index"])

    def test_the_pages_render(self):
        room = self.make_room()
        for path in ("/", "/host", "/play", "/r/" + room["code"], "/api/health"):
            response = self.client.get(path)
            self.assertIn(response.status_code, (200, 302), path)


if __name__ == "__main__":
    unittest.main()
