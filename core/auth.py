import jwt
from rest_framework.response import Response

SECRET_KEY = "finpilot_secret"

def get_user_from_token(request):
    token = request.data.get("token")

    if not token:
        return None, Response({"error": "Token missing"}, status=401)

    try:
        decoded = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return decoded, None
    except Exception:
        return None, Response({"error": "Invalid token"}, status=401)