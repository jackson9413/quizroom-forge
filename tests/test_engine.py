"""Tests for the scoring, parsing and standings logic."""

import unittest

from quizroom import engine


class ScoringTests(unittest.TestCase):
    def test_speed_is_worth_points(self):
        fast = engine.time_points(1000, 0, 20000)
        slow = engine.time_points(1000, 18000, 20000)
        self.assertEqual(fast, 1000)
        self.assertEqual(slow, 460)
        self.assertGreater(fast, slow)

    def test_points_never_fall_below_forty_percent(self):
        self.assertEqual(engine.time_points(1000, 60000, 20000), 400)

    def test_a_wrong_answer_scores_nothing(self):
        points, bonus = engine.score_answer(False, 1000, 20000, 1000, 3)
        self.assertEqual(points, 0)
        self.assertEqual(bonus, 0)

    def test_streak_bonus_is_capped_at_five(self):
        _, bonus = engine.score_answer(True, 20000, 20000, 1000, 9)
        self.assertEqual(bonus, 250)

    def test_room_code_shape(self):
        code = engine.make_code()
        self.assertEqual(len(code), 6)
        for character in code:
            self.assertIn(character, engine.CODE_ALPHABET)


class ParserTests(unittest.TestCase):
    def test_parses_a_block(self):
        text = ("Q: What is the capital of Australia?\n"
                "- Sydney\n- Melbourne\n- Canberra\n- Perth\n"
                "Answer: 3\nExplain: A compromise city.")
        questions = engine.parse_custom_questions(text)
        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["correct_index"], 2)
        self.assertEqual(questions[0]["choices"][2], "Canberra")
        self.assertEqual(questions[0]["explanation"], "A compromise city.")

    def test_answer_can_be_a_letter(self):
        text = "Q: Pick one\nA) first\nB) second\nAnswer: B"
        questions = engine.parse_custom_questions(text)
        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["correct_index"], 1)

    def test_answer_can_be_the_text_of_a_choice(self):
        text = "Q: Pick one\n- first\n- second\nAnswer: second"
        questions = engine.parse_custom_questions(text)
        self.assertEqual(questions[0]["correct_index"], 1)

    def test_a_question_without_an_answer_is_skipped(self):
        text = "Q: Pick one\n- first\n- second\n\nQ: Pick two\n- one\n- two\nAnswer: 1"
        questions = engine.parse_custom_questions(text)
        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["prompt"], "Pick two")

    def test_a_question_without_two_choices_is_skipped(self):
        text = "Q: Only one\n- first\nAnswer: 1"
        self.assertEqual(engine.parse_custom_questions(text), [])

    def test_a_block_may_start_with_the_prompt(self):
        text = "What is 2 plus 2?\n- 3\n- 4\n- 5\nAnswer: 4"
        questions = engine.parse_custom_questions(text)
        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["prompt"], "What is 2 plus 2?")
        self.assertEqual(questions[0]["correct_index"], 1)


class ShuffleTests(unittest.TestCase):
    def test_the_correct_index_follows_the_choice(self):
        items = [{"prompt": "p", "choices": ["a", "b", "c"], "correct_index": 0}]
        for _ in range(25):
            prepared = engine.prepare_questions(items, shuffle=True)
            self.assertEqual(prepared[0]["choices"][prepared[0]["correct_index"]], "a")

    def test_shuffling_can_be_switched_off(self):
        items = [{"prompt": "p", "choices": ["a", "b", "c"], "correct_index": 1}]
        prepared = engine.prepare_questions(items, shuffle=False)
        self.assertEqual(prepared[0]["choices"], ["a", "b", "c"])
        self.assertEqual(prepared[0]["correct_index"], 1)


class StandingsTests(unittest.TestCase):
    def test_ranks_by_score_then_correct_answers(self):
        rows = [
            {"name": "Bo", "score": 100, "correct": 1, "wrong": 1},
            {"name": "Ann", "score": 300, "correct": 3, "wrong": 0},
            {"name": "Cy", "score": 300, "correct": 2, "wrong": 1},
        ]
        standings = engine.build_standings(rows)
        self.assertEqual([item["name"] for item in standings], ["Ann", "Cy", "Bo"])
        self.assertEqual(standings[0]["rank"], 1)
        self.assertEqual(standings[2]["accuracy"], 50.0)


if __name__ == "__main__":
    unittest.main()
