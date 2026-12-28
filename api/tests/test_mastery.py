from datetime import UTC, datetime, timedelta

from learning_api.mastery import Memory, mastery, remember

START = datetime(2026, 1, 1, 21, tzinfo=UTC)


def after(*answers: tuple[float, bool]) -> Memory:
    """Takes (days since the start, right)."""
    return remember(("one", right, START + timedelta(days=day)) for day, right in answers)["one"]


def days_to_wait(memory: Memory, day: float) -> float:
    return (memory.due - START) / timedelta(days=1) - day


def test_the_wait_grows_with_each_right_answer_that_was_due() -> None:
    day, answers, waits = 0, [], []
    for wait in (1, 3, 7, 21, 21):
        answers.append((day, True))
        waits.append(days_to_wait(after(*answers), day) + 8 / 24)
        day += wait
    assert [round(wait, 6) for wait in waits] == [1, 3, 7, 21, 21]


def test_repeating_a_right_answer_the_same_evening_proves_nothing() -> None:
    assert after((0, True), (0.01, True), (0.02, True)) == after((0, True))


def test_an_evening_answer_is_due_the_next_afternoon() -> None:
    assert after((0, True)).due == datetime(2026, 1, 2, 13, tzinfo=UTC)


def test_a_miss_starts_again_but_stays_solved() -> None:
    known = [(0, True), (1, True), (4, True)]
    assert after(*known).step == 3
    missed = after(*known, (11, False))
    assert (missed.step, missed.solved) == (0, True)
    assert not after((0, False)).solved


def test_a_retry_after_a_miss_solves_it_but_counts_only_when_due() -> None:
    missed = after((0, False))
    for soon in (0.01, 0.6):
        retried = after((0, False), (soon, True))
        assert (retried.step, retried.due, retried.solved) == (0, missed.due, True)
    assert after((0, False), (0.01, True), (1, True)).step == 1


def test_mastery_needs_every_exercise_on_three_occasions() -> None:
    once, twice = after((0, True)), after((0, True), (1, True))
    three_times = after((0, True), (1, True), (4, True))
    four_times = after((0, True), (1, True), (4, True), (11, True))
    assert mastery([None, None, None]) == 0
    assert mastery([once, once, once]) == 1 / 3
    assert mastery([four_times, twice, None]) == 5 / 9
    assert mastery([three_times, three_times, four_times]) == 1
