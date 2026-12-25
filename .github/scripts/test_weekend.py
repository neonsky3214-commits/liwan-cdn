"""Проверки разбора реальных форматов афиш. Сеть не используется."""

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import weekend as w

WEEK = """Музыкальные вечера и винная дегустация.
Пт, 25 декабря | 22:00–01:00
DJ Arina Bles

Сб, 26 декабря | 20:00–21:30
Винная дегустация совместно с SimpleWine
Регистрация

Сб, 26 декабря | 21:30–00:30
DJ S1REN

Бронь — по ссылке"""
TASTING = """В субботу приглашаем вас на винную дегустацию, которую Liwan проводит совместно с SimpleWine.
После дегустации вечер продолжится под музыку DJ S1REN.
26 декабря | 20:00–21:30

Бронь — по ссылке"""
TODAY = dt.date(2026, 12, 25)


def parse(text):
    return [
        (e["date"].isoformat(), e["time"], e["name"], e["kind"]) for e in w.events_in({"text": text}, TODAY)
    ]


def page(pid, text, date):
    return (
        f'<div class="tgme_widget_message_wrap"><div data-post="loungeliwan/{pid}">'
        f'<time datetime="{date}T14:00:00+00:00"></time>'
        f'<div class="tgme_widget_message_text">{text.replace(chr(10), "<br>")}</div>'
        f'<a class="tgme_widget_message_photo_wrap" style="background-image:url(\'https://img/{pid}\')"></a></div></div>'
    )


class WeekendTests(unittest.TestCase):
    def test_program(self):
        self.assertEqual(
            parse(WEEK),
            [
                ("2026-12-25", "22:00–01:00", "DJ Arina Bles", "DJ-сет"),
                ("2026-12-26", "20:00–21:30", "Винная дегустация с SimpleWine", "Дегустация"),
                ("2026-12-26", "21:30–00:30", "DJ S1REN", "DJ-сет"),
            ],
        )

    def test_tasting(self):
        self.assertEqual(parse(TASTING), [parse(WEEK)[1]])
        self.assertEqual(parse(TASTING)[0][3], "Дегустация")

    def test_two_acts(self):
        result = parse(
            "26 декабря\nГруппа Taikat и DJ Arina Bles\nВ 19:00 играет группа Taikat, а с 21:30 вечер продолжает DJ Arina Bles"
        )
        self.assertEqual([e[1:3] for e in result], [("19:00", "Группа Taikat"), ("21:30", "DJ Arina Bles")])

    def test_schedule(self):
        self.assertEqual(
            [e[1:3] for e in parse("25.12\n19:30–21:00 — Oriental Band\n21:30–00:30 — DJ Tammy")],
            [("19:30–21:00", "Oriental Band"), ("21:30–00:30", "DJ Tammy")],
        )
        self.assertEqual(
            parse("26 декабря | 9:30\n🎬 «Дюна»")[0], ("2026-12-26", "09:30", "«Дюна»", "Кинопоказ")
        )

    def test_archive(self):
        text = """🎧 Пт, 18 декабря | 22:00–01:00
DJ Kris T Why
🤍 Сб, 19 декабря — день рождения Liwan
19:30–21:00 — Oriental Band (Aisha)
21:30–00:30 — DJ Tammy"""
        self.assertEqual([e[2] for e in parse(text)], ["DJ Kris T Why", "Oriental Band (Aisha)", "DJ Tammy"])
        self.assertEqual(
            parse("🎧 Пт, 11 декабря | 22:00–01:00\nDJ Bbooka\nПятничный сет.")[0][2], "DJ Bbooka"
        )
        self.assertEqual(
            parse("25 ноября | 22:00\nКинопоказ «Отель «Гранд Будапешт»»")[0][2], "«Отель «Гранд Будапешт»»"
        )
        lineup = """🎧 Сб, 5 декабря | 22:00
Винил от DJ ZOZULYA и сет DJ NATA ZZ
С 20:00 DJ ZOZULYA играет на виниле, а с 22:00 вечер продолжит DJ NATA ZZ."""
        self.assertEqual([e[1:3] for e in parse(lineup)], [("20:00", "DJ ZOZULYA"), ("22:00", "DJ NATA ZZ")])
        self.assertFalse(parse("А 19 декабря у Liwan день рождения\nПрограмму покажем позже."))

    def test_dates(self):
        self.assertEqual(
            w.event_dates("1 января, 31.12.2026", TODAY), [dt.date(2027, 1, 1), dt.date(2026, 12, 31)]
        )
        self.assertEqual(w.event_dates("31 декабря", dt.date(2027, 1, 1)), [dt.date(2026, 12, 31)])
        self.assertFalse(w.event_dates("31 февраля и 99.15", TODAY))
        self.assertFalse(parse("26 декабря 29:99\nDJ Test"))
        self.assertFalse(parse("26 декабря | 20:00\nРегистрация\nБронь по ссылке"))

    def test_late_time_and_title(self):
        post = "26 декабря\nDJ S1REN\nВечер в Liwan\nНачало в 21:30–00:30"
        self.assertEqual(parse(post), [("2026-12-26", "21:30–00:30", "DJ S1REN", "DJ-сет")])
        self.assertFalse(parse("26 декабря | 20:00–20:00\nDJ Test"))

    def test_repeated_show(self):
        text = "25.12 и 26.12 | 21:00–23:00\nDJ S1REN"
        self.assertEqual(
            [e[:3] for e in parse(text)],
            [
                ("2026-12-25", "21:00–23:00", "DJ S1REN"),
                ("2026-12-26", "21:00–23:00", "DJ S1REN"),
            ],
        )

    def test_feed(self):
        now = dt.datetime(2026, 12, 25, 10, tzinfo=dt.UTC)

        def fake(url):
            if url.startswith("https://img/"):
                return b"\xff\xd8\xff" + b"a" * 1200 + b"\xff\xd9"
            if "?before=" in url:
                return page(577, WEEK, "2026-12-21").encode()
            return page(592, TASTING, "2026-12-23").encode()

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(w, "OUT", folder),
            patch.object(w, "get", fake),
        ):
            w.main(now)
            f = Path(folder) / "weekend.json"
            data = json.loads(f.read_text())
            self.assertEqual(
                [e["name"] for e in data["events"]],
                ["DJ Arina Bles", "Винная дегустация с SimpleWine", "DJ S1REN"],
            )
            self.assertEqual(data["events"][1]["url"], "https://t.me/loungeliwan/592")
            self.assertTrue(all((Path(folder) / e["img"]).is_file() for e in data["events"]))
            with patch.object(w, "get", return_value=b""), self.assertRaises(RuntimeError):
                w.main(now)
            self.assertEqual(json.loads(f.read_text()), data)
            w.main(dt.datetime(2026, 12, 25, 21, 30, tzinfo=dt.UTC))
            self.assertEqual(json.loads(f.read_text())["events"][0]["name"], "DJ Arina Bles")
            w.main(dt.datetime(2026, 12, 25, 22, 0, tzinfo=dt.UTC))
            self.assertEqual(len(json.loads(f.read_text())["events"]), 2)


if __name__ == "__main__":
    unittest.main()
