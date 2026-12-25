# Главная страница
import datetime
import json
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from app.db import connect
from app.deps import get_current_user
from app.services.exercises_api import get_thumbnails
from app.services.splits import SPLITS
from app.services.weights import compute_p, day_weights

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / 'templates'))

SEX_LABELS = {'male': 'Мужской', 'female': 'Женский'}
MAX_MISSED_ROWS = 400
DAY_INDEX = 1


def _today():
    return datetime.date.today()


def _read_state(conn, user_id, split_key):
    return conn.execute(
        'SELECT * FROM split_state WHERE user_id = ? AND split_key = ?', (user_id, split_key)
    ).fetchone()


def _weights_json(profile, split, day_index, done_count):
    exercises = day_weights(profile, split, day_index, done_count)
    working_kg = exercises[0]['weight_kg'] if exercises else None
    return json.dumps({'working_kg': working_kg, 'exercises': exercises}, ensure_ascii=False)


def _log_missed_days(conn, user_id, profile, state):
    today = _today()
    start_raw = state['day_started_on']
    try:
        start = datetime.date.fromisoformat(start_raw) if start_raw else today
    except ValueError:
        start = today
    yesterday = today - datetime.timedelta(days=1)
    if start > yesterday:
        if not start_raw:
            conn.execute(
                'UPDATE split_state SET day_started_on = ? WHERE user_id = ? AND split_key = ?',
                (today.isoformat(), user_id, state['split_key'])
            )
            conn.commit()
        return

    weights_json = _weights_json(
        profile, SPLITS.get(state['split_key']), DAY_INDEX, state['done_count']
    )
    day = start
    added = 0
    while day <= yesterday and added < MAX_MISSED_ROWS:
        conn.execute(
            'INSERT INTO workout_log (user_id, day_index, log_date, status, weights_json) '
            "VALUES (?, ?, ?, 'missed', ?)",
            (user_id, DAY_INDEX, day.isoformat(), weights_json)
        )
        added += 1
        day += datetime.timedelta(days=1)
    conn.execute(
        'UPDATE split_state SET day_started_on = ? WHERE user_id = ? AND split_key = ?',
        (today.isoformat(), user_id, state['split_key'])
    )
    conn.commit()


# профиль и прогресс
def _user_data(conn, user):
    profile = conn.execute('SELECT * FROM profiles WHERE user_id = ?', (user['id'],)).fetchone()
    if profile is None:
        return None, None
    selected = conn.execute(
        'SELECT split_key FROM user_state WHERE user_id = ?', (user['id'],)
    ).fetchone()
    if selected is None or selected['split_key'] not in SPLITS:
        return profile, None
    split_key = selected['split_key']
    state = _read_state(conn, user['id'], split_key)
    if state is None:
        conn.execute(
            'INSERT INTO split_state (user_id, split_key, done_count, day_started_on) '
            'VALUES (?, ?, 0, ?)',
            (user['id'], split_key, _today().isoformat())
        )
        conn.commit()
        state = _read_state(conn, user['id'], split_key)
    return profile, state


#главная 
@router.get('/dashboard')
def dashboard_page(request: Request):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)
    conn = connect()
    try:
        profile, state = _user_data(conn, user)
        if profile is None:
            return RedirectResponse('/profile', status_code=303)
        if state is None:
            return RedirectResponse('/setup', status_code=303)

        _log_missed_days(conn, user['id'], profile, state)
        state = _read_state(conn, user['id'], state['split_key'])

        split = SPLITS[state['split_key']]
        exercises = day_weights(profile, split, DAY_INDEX, state['done_count'])
        thumbs = get_thumbnails(conn, [ex['name'] for ex in exercises])
        for ex in exercises:
            ex['image_url'] = thumbs.get(ex['name'])

        return templates.TemplateResponse(
            request,
            'dashboard.html',
            {
                'page_title': 'Главная',
                'user': user,
                'profile': profile,
                'sex_label': SEX_LABELS.get(profile['sex'], '—'),
                'p_value': compute_p(profile),
                'split': split,
                'day_title': split['days'][DAY_INDEX - 1]['title'],
                'done_count': state['done_count'],
                'goal_index': state['done_count'] + 1,
                'goal_weight': exercises[0]['weight_kg'] if exercises else None,
                'exercises': exercises
            }
        )
    finally:
        conn.close()


# если цель достигнута
@router.post('/dashboard/complete')
def complete_day(request: Request):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)
    conn = connect()
    try:
        profile, state = _user_data(conn, user)
        if profile is None:
            return RedirectResponse('/profile', status_code=303)
        if state is None:
            return RedirectResponse('/setup', status_code=303)

        _log_missed_days(conn, user['id'], profile, state)
        state = _read_state(conn, user['id'], state['split_key'])

        split = SPLITS[state['split_key']]
        conn.execute(
            'INSERT INTO workout_log (user_id, day_index, log_date, status, weights_json) '
            "VALUES (?, ?, ?, 'done', ?)",
            (
                user['id'],
                DAY_INDEX,
                _today().isoformat(),
                _weights_json(profile, split, DAY_INDEX, state['done_count'])
            )
        )
        # счетчик, чтобы +2,5 кг
        conn.execute(
            'UPDATE split_state SET done_count = done_count + 1, day_started_on = ? '
            'WHERE user_id = ? AND split_key = ?',
            (_today().isoformat(), user['id'], state['split_key'])
        )
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse('/dashboard', status_code=303)