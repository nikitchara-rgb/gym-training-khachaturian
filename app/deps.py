from app.db import connect

COOKIE_NAME = 'session_token'


def get_current_user(request):
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    conn = connect()
    try:
        return conn.execute(
            'SELECT u.id, u.username '
            'FROM sessions s JOIN users u ON u.id = s.user_id '
            'WHERE s.token = ?',
            (token,)
        ).fetchone()
    finally:
        conn.close()