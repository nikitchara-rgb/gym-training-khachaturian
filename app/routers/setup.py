# Выбор сплита
import datetime
from pathlib import Path
from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from app.db import connect
from app.deps import get_current_user
from app.services.splits import SPLITS

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / 'templates'))


def _today():
    return datetime.date.today().isoformat()


def _page(request, user, error=''):
    conn = connect()
    try:
        row = conn.execute(
            'SELECT split_key FROM user_state WHERE user_id = ?', (user['id'],)
        ).fetchone()
    finally:
        conn.close()
    return templates.TemplateResponse(
        request,
        'setup.html',
        {
            'page_title': 'Выбор сплита',
            'user': user,
            'splits': SPLITS,
            'current_split': row['split_key'] if row else None,
            'error': error
        }
    )


# доступные
@router.get('/setup')
def setup_page(request: Request):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)
    return _page(request, user)


# сохранение выбора
@router.post('/setup')
def save_setup(request: Request, split_key: str = Form('')):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)
    if split_key not in SPLITS:
        return _page(request, user, 'Выберите один из предложенных наборов')

    conn = connect()
    try:
        selected = conn.execute(
            'SELECT split_key FROM user_state WHERE user_id = ?', (user['id'],)
        ).fetchone()
        if conn.execute(
            'SELECT 1 FROM split_state WHERE user_id = ? AND split_key = ?',
            (user['id'], split_key)
        ).fetchone() is None:
            conn.execute(
                'INSERT INTO split_state (user_id, split_key, done_count, day_started_on) '
                'VALUES (?, ?, 0, ?)',
                (user['id'], split_key, _today())
            )
        if selected is None:
            conn.execute(
                'INSERT INTO user_state (user_id, split_key) VALUES (?, ?)',
                (user['id'], split_key)
            )
        elif selected['split_key'] != split_key:
            conn.execute(
                'UPDATE split_state SET day_started_on = ? WHERE user_id = ? AND split_key = ?',
                (_today(), user['id'], split_key)
            )
            conn.execute(
                'UPDATE user_state SET split_key = ? WHERE user_id = ?',
                (split_key, user['id'])
            )
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse('/dashboard', status_code=303)