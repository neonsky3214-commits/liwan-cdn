"""Блок Weekend на сайте Liwan: забирает свежие афиши из публичного канала t.me/loungeliwan.

Разбираем посты с фото и явной датой. Приоритет:
  1) с хештегом #weekend (или #афиша) за последние WINDOW_DAYS дней;
  2) если таких нет — посты с фото, где в тексте есть слова про DJ, музыку, кинопоказ и т.п.
Результат: weekend/weekend.json + картинки weekend/<id>.jpg (отдаются через GitHub Pages).
Запускается GitHub Actions по расписанию (.github/workflows/weekend.yml). Без зависимостей.
"""

import datetime as dt
import html
import itertools
import json
import os
import re
import urllib.request

CHANNEL = "loungeliwan"
WINDOW_DAYS = 10
MAX_ITEMS = 4
TAGS = re.compile(r"#(weekend|викенд|уикенд|афиша)\b", re.IGNORECASE)
EVENT = re.compile(
    r"\bDJ\b|диджей|ди-джей|\bсет\b|сеты|кинопоказ|\bкино\b|на экране|концерт|живая музыка|живой звук|музыкальн|вечеринк|дегустаци|выступлен|начало в \d|\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}",
    re.IGNORECASE,
)
MONTHS = [
    "январ",
    "феврал",
    "март",
    "апрел",
    "ма",
    "июн",
    "июл",
    "август",
    "сентябр",
    "октябр",
    "ноябр",
    "декабр",
]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "weekend")
UA = {"User-Agent": "Mozilla/5.0 (compatible; liwan-weekend/1.0)"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=12).read()


def posts(page_html):
    for block in re.split(r'(?=<div class="tgme_widget_message_wrap)', page_html)[1:]:
        pid = re.search(rf'data-post="{CHANNEL}/(\d+)"', block)
        when = re.search(r'<time datetime="([^"]+)"', block)
        if not pid or not when:
            continue
        txt = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', block, re.DOTALL)
        raw = txt.group(1) if txt else ""
        text = html.unescape(re.sub(r"<br\s*/?>", "\n", raw))
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"[ \t ]+", " ", text).strip()
        imgs = re.findall(
            r"tgme_widget_message_(?:photo_wrap|video_thumb)[^>]*background-image:url\('([^']+)'\)", block
        )
        yield {"id": int(pid.group(1)), "date": when.group(1), "text": text, "imgs": imgs}


MSK = dt.timezone(dt.timedelta(hours=3))
DATE_RX = re.compile(
    r"(?<![\d.])(\d{1,2})\.(\d{2})(?:\.(20\d\d))?\b(?!\.\d)|"
    r"\b(\d{1,2})[ \t]+(январ[ья]|феврал[ья]|марта?|апрел[ья]|ма[яй]|июн[ья]|июл[ья]|"
    r"августа?|сентябр[ья]|октябр[ья]|ноябр[ья]|декабр[ья])\b(?:[ \t]+(20\d\d)\b)?",
    re.IGNORECASE,
)
CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d"
TIME_RX = re.compile(rf"(?<!\d)({CLOCK})(?:[ \t]*[-–—][ \t]*({CLOCK}))?(?!\d)")
NOISE = re.compile(
    r"понедельник|вторник|среда|четверг|пятница|суббота|воскресенье|\b(пн|вт|ср|чт|пт|сб|вс)\b|начало в|начало|бронь.*|регистраци[яию].*|по ссылке|https?://\S+",
    re.IGNORECASE,
)


def event_dates(text, posted):
    """Сохраняем порядок дат. Год без подписи привязываем к публикации, включая декабрь/январь."""
    result = []
    for match in DATE_RX.finditer(text):
        d, number, year, day, month, y = match.groups()
        m = (
            int(number)
            if number
            else next(i + 1 for i, word in enumerate(MONTHS) if month.lower().startswith(word))
        )
        years = [int(year or y)] if year or y else range(posted.year - 1, posted.year + 2)
        choices = []
        for yy in years:
            try:
                choices.append(dt.date(yy, m, int(d or day)))
            except ValueError:
                pass
        if choices:
            result.append(min(choices, key=lambda x: abs((x - posted).days)))
    return result


def clean(t):
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]", "", t)
    return re.sub(r"\s+", " ", t).strip(" ,.|—–-:")


def name_in(text):
    """имя артиста или название: «в кавычках», DJ Имя, слово капсом"""
    q = re.search(r"«([^«»\n]*(?:«[^»\n]+»[^«»\n]*)?)»", text)
    if q:
        return "«" + q.group(1).strip() + "»"
    dj = re.search(r"\b(?i:DJ)[ \t]+([A-ZА-ЯЁ0-9][\w.\-]*(?:[ \t]+[A-ZА-ЯЁ0-9][\w.\-]*){0,2})", text)
    if dj:
        return "DJ " + dj.group(1).rstrip(".")
    caps = [
        w
        for w in re.findall(r"\b[A-ZА-ЯЁ][A-ZА-ЯЁ0-9.\-]{3,}(?:[ \t]+[A-ZА-ЯЁ][A-ZА-ЯЁ0-9.\-]{2,})?\b", text)
        if w not in ("LIWAN", "DJ")
    ]
    return caps[0] if caps else ""


def kind_of(text):
    t = text.lower()
    if "🎬" in text:
        return "Кинопоказ"
    if "🎧" in text:
        return "DJ-сет"
    if "кино" in t or "экран" in t or "фильм" in t:
        return "Кинопоказ"
    if re.search(r"\bdj\b|диджей|\bсет", t):
        return "DJ-сет"
    if "живая музыка" in t or "живой звук" in t or "концерт" in t:
        return "Живая музыка"
    if "звучит" in t or "музык" in t:
        return "Музыкальный вечер"
    return "Вечер в Liwan"


ACT_SPLIT = re.compile(r"\s+(?:и|&|\+)\s+|\s*,\s*")
GENERIC = {"группа", "группы", "dj", "диджей", "дуэт", "трио", "бэнд", "band", "live"}


def span(m):
    return "–".join(t.zfill(5) for t in m.groups() if t)


def act_kind(name, fallback):
    n = name.lower()
    if re.search(r"\bdj\b|диджей", n):
        return "DJ-сет"
    if re.search(r"групп|бэнд|band|дуэт|трио|квартет|концерт|live", n):
        return "Живая музыка"
    return (
        "Живая музыка" if fallback == "DJ-сет" else fallback
    )  # не DJ в один вечер с DJ — скорее всего, живое выступление


def acts_in(title, desc):
    """несколько выступлений в один день: «Группа Taikat и DJ Arina Bles» + «В 19:00 играет группа Taikat,
    а с 21:30 вечер продолжает DJ Arina Bles» → [(имя, время)]. Не уверены в разборе — пустой список."""
    names = [clean(x) for x in ACT_SPLIT.split(title) if len(clean(x)) > 1]
    times = list(TIME_RX.finditer(desc))
    if len(names) < 2 or len(times) < len(names):
        return []
    if any(
        not re.match(r"[A-ZА-ЯЁ0-9«\"]", n) for n in names
    ):  # «Чай и музыка» — название вечера, а не список исполнителей
        return []
    clauses = [c for c in re.split(r"[,.;!?\n]|\s+а\s+", desc) if TIME_RX.search(c)]
    out = []
    for k, n in enumerate(names):
        toks = [t for t in re.findall(r"[\wёЁ]{3,}", n.lower()) if t not in GENERIC]
        hit = next((c for c in clauses if any(t in c.lower() for t in toks)), None)
        m = TIME_RX.search(hit) if hit else times[k]  # не нашли по имени — по порядку упоминания
        out.append((n, span(m)))
    return out if len({t for _, t in out}) == len(out) else []  # одно время на двоих — разбор не удался


def event_info(block, fallback=""):
    """Локальная подпись важнее упоминаний других артистов в общем анонсе."""
    head = "\n".join(
        clean(line)
        for line in TIME_RX.sub("", NOISE.sub("", DATE_RX.sub("", TAGS.sub("", block)))).splitlines()
    ).strip()
    context = head or fallback
    if re.search(r"дегустаци", context, re.IGNORECASE) and not re.match(r"^DJ\s", context, re.IGNORECASE):
        title = (
            "Винная дегустация" if re.search(r"\bвин\w*|simplewine", context, re.IGNORECASE) else "Дегустация"
        )
        if re.search(r"simplewine", context, re.IGNORECASE):
            title += " с SimpleWine"
        return title, "Дегустация"
    kind = kind_of(block)
    if kind == "Вечер в Liwan" and not head:
        kind = kind_of(fallback)
    name = name_in(context)
    if not name:
        name = next((line for line in head.splitlines() if 2 < len(line) <= 48), "")
    if re.search(r"\b(band|группа|дуэт|трио|квартет)\b", name, re.IGNORECASE):
        kind = "Живая музыка"
    return name, kind


def events_in(post, posted):
    """Одна дата может содержать несколько отдельных интервалов и повторяться в афише."""
    lines = [s.strip() for s in post["text"].splitlines() if s.strip()]
    idx = [i for i, line in enumerate(lines) if DATE_RX.search(line)]
    result = []

    def add(date, time, name, kind):
        name = clean(name)
        if time and "–" in time and time[:5] == time[-5:]:
            return
        if name and (time or kind != "Вечер в Liwan" or TAGS.search(post["text"])):
            result.append({"date": date, "time": time, "name": name, "kind": kind})

    for k, i in enumerate(idx):
        dates = event_dates(lines[i], posted)
        if not dates:
            continue
        block = lines[i : idx[k + 1] if k + 1 < len(idx) else i + 5]
        timed = [line for line in block if TIME_RX.search(line)]
        if any(re.search(r"\d+:\d+", TIME_RX.sub("", line)) for line in block):
            continue
        # Анонс иногда содержит общее время в заголовке и несколько сетов в одной строке ниже.
        split = False
        for line in timed:
            matches = list(TIME_RX.finditer(line))
            if len(matches) > 1:
                names = [
                    name_in(line[m.end() : matches[k + 1].start() if k + 1 < len(matches) else None])
                    for k, m in enumerate(matches)
                ]
                if all(names) and len(set(names)) == len(names) and all(n.startswith("DJ ") for n in names):
                    for m, name in zip(matches, names):
                        add(dates[0], span(m), name, "DJ-сет")
                    split = True
                    break
        if split:
            continue
        if not TIME_RX.search(block[0]) and len(block) > 2:
            acts = acts_in(block[1], "\n".join(block[2:]))
            if acts:
                for name, time in acts:
                    add(dates[0], time, name, act_kind(name, kind_of(post["text"])))
                continue
        if len(timed) > 1:
            for line in timed:
                add(dates[0], span(TIME_RX.search(line)), *event_info(line))
            continue
        detail = "\n".join(block[:3])
        fallback = "\n".join(lines[:i]) if len(idx) == 1 else ""
        # Время может стоять после нескольких строк описания, за пределами короткого заголовка.
        if timed and timed[0] not in block[:3]:
            detail += "\n" + timed[0]
        time = span(TIME_RX.search(timed[0])) if timed else None
        title, kind = event_info(detail, fallback)
        # Повторяем один сеанс только для явного перечисления, без догадок о диапазонах.
        positions = list(DATE_RX.finditer(lines[i]))
        repeated = (
            len(dates) == len(positions)
            and len(dates) > 1
            and all(
                lines[i][a.end() : b.start()].strip().casefold() in {",", "и", "/"}
                for a, b in itertools.pairwise(positions)
            )
        )
        for date in dict.fromkeys(dates if repeated else dates[:1]):
            add(date, time, title, kind)
    return result


def title_of(text):
    text = TAGS.sub("", text)
    lines = [l.strip(" .—-") for l in text.split("\n") if len(l.strip()) > 2]
    t = lines[0] if lines else "Афиша Liwan"
    t = re.sub(r"[\U0001F000-\U0001FAFF☀-➿️]", "", t).strip()
    return (t[:90] + "…") if len(t) > 92 else t


def collect(now):
    """Канал отдаёт лишь последние сообщения. Альбомы вытесняют даже недавние афиши."""
    base = f"https://t.me/s/{CHANNEL}"
    found = {}
    url = base
    for _ in range(5):
        page = list(posts(get(url).decode("utf-8", "replace")))
        if not page:
            if not found:
                raise RuntimeError("Telegram не вернул постов — предыдущая афиша сохранена")
            break
        oldest = min(page, key=lambda p: p["id"])
        if oldest["id"] in found:
            break
        for p in page:
            found.setdefault(p["id"], p)
        if (now - dt.datetime.fromisoformat(oldest["date"])).days >= WINDOW_DAYS:
            break
        url = f"{base}?before={oldest['id']}"
    # В загруженную неделю входит вся доступная лента. При большом числе публикаций
    # проверяем также оба редакторских тега через поиск Telegram.
    if (now - dt.datetime.fromisoformat(oldest["date"])).days < WINDOW_DAYS:
        for tag in ("%23weekend", "%23%D0%B0%D1%84%D0%B8%D1%88%D0%B0"):
            for p in posts(get(f"{base}?q={tag}").decode("utf-8", "replace")):
                found.setdefault(p["id"], p)
    return sorted(found.values(), key=lambda p: p["id"], reverse=True)


def upcoming(e, now):
    """Без времени — до полуночи, без окончания — четыре часа, иначе до конца интервала."""
    midnight = dt.datetime.combine(e["date"], dt.time(), MSK)
    if not e["time"]:
        return now < midnight + dt.timedelta(days=1)
    start, _, end = e["time"].partition("–")
    finish = dt.datetime.combine(e["date"], dt.time.fromisoformat(end or start), MSK)
    if not end:
        finish += dt.timedelta(hours=4)
    elif end <= start:
        finish += dt.timedelta(days=1)
    return now < finish


def main(now=None):
    now = now or dt.datetime.now(dt.UTC)
    fresh = []
    for p in collect(now):
        posted = dt.datetime.fromisoformat(p["date"])
        if not p["imgs"] or (now - posted).days >= WINDOW_DAYS:
            continue
        if not (TAGS.search(p["text"]) or EVENT.search(p["text"])):
            continue
        p["events"] = [e for e in events_in(p, posted.astimezone(MSK).date()) if upcoming(e, now)]
        if p["events"]:
            fresh.append(p)
    tagged = [p for p in fresh if TAGS.search(p["text"])]
    pick = tagged or fresh
    os.makedirs(OUT, exist_ok=True)
    candidates = {}
    for p in pick:
        for e in p["events"]:
            # Анонс конкретного мероприятия уточняет общую афишу. Разные слоты в один день сохраняем.
            key = (e["date"], (e["time"] or "")[:5], e["name"].casefold())
            if key not in candidates or len(p["events"]) < len(candidates[key][1]["events"]):
                candidates[key] = (e, p)
    items, events, keep = [], [], set()
    for key in sorted(candidates):
        e, p = candidates[key]
        name = f"{p['id']}.jpg"
        url = f"https://t.me/{CHANNEL}/{p['id']}"
        if name not in keep:
            if len(keep) >= MAX_ITEMS:
                continue
            path = os.path.join(OUT, name)
            if not os.path.isfile(path) or not os.path.getsize(path):
                image = get(html.unescape(p["imgs"][0]))
                if not image.startswith(b"\xff\xd8\xff"):
                    raise ValueError(f"Неверный JPEG для поста {p['id']}")
                with open(path + ".tmp", "wb") as f:
                    f.write(image)
                os.replace(path + ".tmp", path)
            keep.add(name)
            items.append(
                {
                    "id": p["id"],
                    "url": url,
                    "date": p["date"][:10],
                    "when": sorted({x["date"].isoformat() for x in p["events"]}),
                    "title": title_of(p["text"]),
                    "img": name,
                }
            )
        events.append(dict(e, date=e["date"].isoformat(), url=url, img=name))
        if len(events) == 6:
            break
    data = {
        "channel": f"https://t.me/{CHANNEL}",
        "mode": "tag" if tagged else "auto",
        "events": events,
        "items": items,
    }
    path = os.path.join(OUT, "weekend.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)
    for name in os.listdir(OUT):
        if re.fullmatch(r"\d+\.jpg", name) and name not in keep:
            os.remove(os.path.join(OUT, name))
    print("События:", [(e["date"], e["time"], e["name"]) for e in events])


if __name__ == "__main__":
    main()
