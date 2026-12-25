# Профиль
from pathlib import Path
from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.db import connect
from app.deps import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / 'templates'))

# форма профиля
def _form(request, user, sex, height_cm, weight_kg, error=''):
    return templates.TemplateResponse(
        request,
        'profile.html',
        {
            'page_title': 'Профиль',
            'user': user,
            'sex': sex,
            'height_cm': height_cm,
            'weight_kg': weight_kg,
            'error': error
        }
    )


@router.get('/profile')
def profile_page(request: Request):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)
    conn = connect()
    try:
        row = conn.execute('SELECT * FROM profiles WHERE user_id = ?', (user['id'],)).fetchone()
    finally:
        conn.close()
    if row is None:
        return _form(request, user, '', '', '')
    return _form(request, user, row['sex'] or '', row['height_cm'] or '', row['weight_kg'] or '')


# сохранение
@router.post('/profile')
def save_profile(
    request: Request,
    sex: str = Form(''),
    height_cm: str = Form(''),
    weight_kg: str = Form('')
):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)

    sex = sex.strip()
    if sex not in ('male', 'female'):
        return _form(request, user, sex, height_cm, weight_kg, 'Выберите пол')
    try:
        height = int(float(height_cm))
    except ValueError:
        return _form(request, user, sex, height_cm, weight_kg, 'Рост должен быть числом')
    if not 100 <= height <= 250:
        return _form(request, user, sex, height_cm, weight_kg, 'Рост должен быть от 100 до 250 см')
    try:
        weight = float(weight_kg)
    except ValueError:
        return _form(request, user, sex, height_cm, weight_kg, 'Вес должен быть числом')
    if not 30 <= weight <= 250:
        return _form(request, user, sex, height_cm, weight_kg, 'Вес должен быть от 30 до 250 кг')

    conn = connect()
    try:
        conn.execute(
            'INSERT INTO profiles (user_id, sex, height_cm, weight_kg) VALUES (?, ?, ?, ?) '
            'ON CONFLICT(user_id) DO UPDATE SET sex = excluded.sex, '
            'height_cm = excluded.height_cm, weight_kg = excluded.weight_kg',
            (user['id'], sex, height, weight)
        )
        conn.commit()
    finally:
        conn.close()
    # дальше или перекинет на /setup или на /dashboards
    return RedirectResponse('/', status_code=303)
