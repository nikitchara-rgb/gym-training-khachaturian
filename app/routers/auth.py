# авторизация
import datetime
import hashlib
import hmac
import secrets
import sqlite3
from pathlib import Path
from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from app.db import connect
from app.deps import COOKIE_NAME, get_current_user

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / 'templates'))

COOKIE_MAX_AGE = 7 * 24 * 3600


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 120_000).hex()

def _index(request, error='', show_register=False):
    return templates.TemplateResponse(
        request,
        'index.html',
        {
            'page_title': 'Вход и регистрация',
            'user': None,
            'error': error,
            'show_register': show_register
        }
    )

# начало сессии
def _start_session(conn, user_id, response):
    token = secrets.token_hex(32)
    conn.execute(
        'INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)',
        (token, user_id, _now())
    )
    conn.commit()
    response.set_cookie(
        COOKIE_NAME, token, max_age=COOKIE_MAX_AGE, httponly=True, samesite='lax', path='/'
    )
    return response


@router.get('/')
def index(request: Request):
    user = get_current_user(request)
    if user is None:
        return _index(request)
    conn = connect()
    try:
        has_profile = conn.execute(
            'SELECT 1 FROM profiles WHERE user_id = ?', (user['id'],)
        ).fetchone()
        state = conn.execute(
            'SELECT split_key FROM user_state WHERE user_id = ?', (user['id'],)
        ).fetchone()
    finally:
        conn.close()
    if not has_profile:
        return RedirectResponse('/profile', status_code=303)
    if state is None or not state['split_key']:
        return RedirectResponse('/setup', status_code=303)
    return RedirectResponse('/dashboard', status_code=303)


@router.post('/register')
def register(request: Request, username: str = Form(''), password: str = Form('')):
    username = username.strip()
    if not username or not password:
        return _index(request, 'Заполните имя пользователя и пароль', show_register=True)
    salt = secrets.token_hex(16)
    conn = connect()
    try:
        try:
            created = conn.execute(
                'INSERT INTO users (username, password_hash, salt, created_at) VALUES (?, ?, ?, ?)',
                (username, _hash_password(password, salt), salt, _now())
            )
        except sqlite3.IntegrityError:
            return _index(request, 'Такое имя пользователя уже занято', show_register=True)
        conn.commit()
        return _start_session(conn, created.lastrowid, RedirectResponse('/', status_code=303))
    finally:
        conn.close()


# создание сессии
@router.post('/login')
def login(request: Request, username: str = Form(''), password: str = Form('')):
    username = username.strip()
    if not username or not password:
        return _index(request, 'Заполните имя пользователя и пароль')
    conn = connect()
    try:
        row = conn.execute(
            'SELECT id, password_hash, salt FROM users WHERE username = ?', (username,)
        ).fetchone()
        if row is None or not hmac.compare_digest(
            row['password_hash'], _hash_password(password, row['salt'])
        ):
            return _index(request, 'Неверное имя пользователя или пароль')
        return _start_session(conn, row['id'], RedirectResponse('/', status_code=303))
    finally:
        conn.close()


@router.post('/logout')
def logout(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        conn = connect()
        try:
            conn.execute('DELETE FROM sessions WHERE token = ?', (token,))
            conn.commit()
        finally:
            conn.close()
    response = RedirectResponse('/', status_code=303)
    response.delete_cookie(COOKIE_NAME, path='/')
    return response
