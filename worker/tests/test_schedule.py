from datetime import UTC, datetime

from learning_worker.schedule import after_review, reminder_after


def day(number: int, hour: int = 20) -> datetime:
    return datetime(2027, 1, number, hour, tzinfo=UTC)


def test_known_cards_come_back_after_1_3_7_and_21_days():
    card = None
    gaps = []
    for _ in range(5):
        now = card.due if card else day(1)
        card = after_review(card, True, now)
        gaps.append((card.due.date() - now.date()).days)
    assert gaps == [1, 3, 7, 21, 21]


def test_a_missed_card_starts_again():
    card = after_review(after_review(None, True, day(1)), False, day(2))
    assert (card.step, card.due) == (0, day(3, 8))


def test_knowing_a_card_early_keeps_its_date():
    card = after_review(None, True, day(1))
    assert after_review(card, True, day(1, 22)).due == card.due


def test_a_card_counts_from_the_start_of_its_day():
    card = after_review(None, True, day(1))
    assert after_review(card, True, day(2, 1)).step == 2


def test_a_reminder_goes_out_the_first_morning_when_it_is_due():
    assert reminder_after(day(1, 7)) == day(1, 8)
    assert reminder_after(day(1, 8)) == day(1, 8)
    assert reminder_after(day(1, 9)) == day(2, 8)
