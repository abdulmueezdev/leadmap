from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from jose import jwt, JWTError
from app.core.config import settings

class SupabaseAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # We only protect /v1/* endpoints
        if not request.url.path.startswith("/v1/"):
            return await call_next(request)

        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return JSONResponse(status_code=401, content={"errors": ["Missing or invalid Authorization header"], "data": None, "meta": None})
        
        token = auth_header.split(" ")[1]
        
        try:
            # Supabase signs JWTs with the SUPABASE_JWT_SECRET
            # The algorithm is HS256 and the audience is 'authenticated'
            payload = jwt.decode(
                token, 
                settings.SUPABASE_JWT_SECRET, 
                algorithms=["HS256"], 
                options={"verify_aud": False}
            )
            
            # Extract user ID (Supabase uses 'sub' for the user UUID)
            user_id = payload.get("sub")
            if not user_id:
                return JSONResponse(status_code=401, content={"errors": ["Invalid token: missing subject"], "data": None, "meta": None})
                
            # Attach user_id to request state so other parts of the app can access it
            request.state.user_id = user_id
            
        except JWTError as e:
            return JSONResponse(status_code=401, content={"errors": [f"Invalid token: {str(e)}"], "data": None, "meta": None})
            
        return await call_next(request)

from uuid import UUID

def get_current_user(request: Request) -> UUID:
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return UUID(user_id)
