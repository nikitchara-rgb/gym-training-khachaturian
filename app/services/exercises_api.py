import datetime

import httpx

DATA_URL = 'https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json'
IMAGE_BASE = 'https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/'

RU_TO_EN = {
    'Жим штанги лёжа': (
        'Barbell_Bench_Press_-_Medium_Grip',
        'Базовый жим лёжа: грудные мышцы, передние дельты и трицепс.'
    ),
    'Вертикальная тяга': (
        'Wide-Grip_Lat_Pulldown',
        'Тяга верхнего блока к груди — широчайшие мышцы спины.'
    ),
    'Горизонтальная тяга': (
        'Seated_Cable_Rows',
        'Тяга нижнего блока сидя — середина спины и широчайшие.'
    ),
    'Подъём на бицепс в тренажёре': (
        'Machine_Bicep_Curl',
        'Изолированная работа на бицепс в тренажёре, без нагрузки на кисти.'
    ),
    'Подъём штанги на бицепс': (
        'Barbell_Curl',
        'Классический подъём штанги стоя — бицепс.'
    ),
    'Приседания со штангой': (
        'Barbell_Squat',
        'Базовое приседание: квадрицепс, ягодицы и мышцы корпуса.'
    ),
    'Жим ногами в тренажёре': (
        'Leg_Press',
        'Жим платформы ногами — квадрицепс без осевой нагрузки на поясницу.'
    ),
    'Сгибание ног в тренажёре': (
        'Lying_Leg_Curls',
        'Изолированная работа на бицепс бедра лёжа.'
    ),
    'Становая тяга': (
        'Barbell_Deadlift',
        'Базовое упражнение: поясница, ягодицы, бицепс бедра и корпус.'
    ),
    'Гиперэкстензия': (
        'Hyperextensions_Back_Extensions',
        'Подъём корпуса на римском стуле — поясница и ягодицы.'
    )
}

MUSCLES = {
    'chest': 'грудь',
    'lats': 'широчайшие',
    'middle back': 'середина спины',
    'lower back': 'поясница',
    'biceps': 'бицепс',
    'quadriceps': 'квадрицепс',
    'hamstrings': 'бицепс бедра',
    'glutes': 'ягодицы',
    'triceps': 'трицепс',
    'shoulders': 'плечи'
}
EQUIPMENT = {
    'barbell': 'штанга',
    'cable': 'тросовый блок',
    'machine': 'тренажёр',
    'other': '',
    'body only': 'свой вес'
}

_catalog = None


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def _load_catalog():
    global _catalog
    if _catalog is None:
        try:
            resp = httpx.get(DATA_URL, timeout=15, follow_redirects=True)
            resp.raise_for_status()
            _catalog = {item['id']: item for item in resp.json()}
        except Exception:
            _catalog = {}
    return _catalog


def _info(ex_id):
    entry = _load_catalog().get(ex_id)
    if not entry:
        return ''
    parts = []
    equipment = EQUIPMENT.get(entry.get('equipment'), entry.get('equipment') or '')
    if equipment:
        parts.append(f"Инвентарь: {equipment}")
    muscles = ', '.join(MUSCLES.get(m, m) for m in entry.get('primaryMuscles') or [])
    if muscles:
        parts.append(f"Мышцы: {muscles}")
    return ' · '.join(parts)


def get_cards(conn, names):
    cards = []
    for name in names:
        known = RU_TO_EN.get(name)
        if not known:
            continue
        ex_id, description = known
        image_url = IMAGE_BASE + ex_id + '/0.jpg'
        cached = conn.execute(
            'SELECT image_url, info FROM exercise_cache WHERE term = ?', (ex_id,)
        ).fetchone()
        if cached is not None:
            image_url = cached['image_url']
            info = cached['info'] or ''
        else:
            info = _info(ex_id)
            if info:
                conn.execute(
                    'INSERT OR REPLACE INTO exercise_cache (term, image_url, fetched_at, info) '
                    'VALUES (?, ?, ?, ?)',
                    (ex_id, image_url, _now(), info)
                )
                conn.commit()
        cards.append({
            'name': name,
            'image_url': image_url,
            'description': description,
            'info': info
        })
    return cards


def get_thumbnails(conn, names):
    return {card['name']: card['image_url'] for card in get_cards(conn, names)}

