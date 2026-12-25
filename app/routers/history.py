# история
import json
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.db import connect
from app.deps import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / 'templates'))

def _weight_text(weights_json):
    try:
        data = json.loads(weights_json or '{}')
    except ValueError:
        return '—'
    working_kg = data.get('working_kg')
    if working_kg is None:
        return '—'
    count = len(data.get('exercises') or [])
    text = f"{working_kg} кг"
    if count:
        text += f" × {count} упр."
    return text

# записи клиента
@router.get('/history')
def history_page(request: Request):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)
    conn = connect()
    try:
        rows = conn.execute(
            'SELECT log_date, status, weights_json FROM workout_log '
            'WHERE user_id = ? ORDER BY log_date DESC, id DESC',
            (user['id'],)
        ).fetchall()
    finally:
        conn.close()
    records = [
        {
            'log_date': row['log_date'],
            'status': row['status'],
            'weight_text': _weight_text(row['weights_json'])
        }
        for row in rows
    ]
    return templates.TemplateResponse(
        request, 'history.html', {'page_title': 'История', 'user': user, 'records': records}
    )