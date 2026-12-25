# все упражнения
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.db import connect
from app.deps import get_current_user
from app.services.exercises_api import get_cards
from app.services.splits import SPLITS

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / 'templates'))


# инфа об упражнениях
@router.get('/exercises')
def exercises_page(request: Request):
    user = get_current_user(request)
    if user is None:
        return RedirectResponse('/', status_code=303)
    conn = connect()
    try:
        groups = []
        for split in SPLITS.values():
            names = [ex['name'] for day in split['days'] for ex in day['exercises']]
            groups.append({'title': split['title'], 'cards': get_cards(conn, names)})
    finally:
        conn.close()
    return templates.TemplateResponse(
        request,
        'exercises.html',
        {'page_title': 'Упражнения', 'user': user, 'groups': groups}
    )
