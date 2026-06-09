from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from jose import jwt, JWTError
import logging
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.all_models import User
from sqlalchemy.dialects.postgresql import insert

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
                
            email = payload.get("email", f"{user_id}@example.com")
            
            # Upsert user into our DB
            async with AsyncSessionLocal() as session:
                stmt = insert(User).values(id=user_id, email=email).on_conflict_do_nothing()
                await session.execute(stmt)
                await session.commit()

            # Attach user_id to request state so other parts of the app can access it
            request.state.user_id = user_id
            
        except JWTError as e:
            return JSONResponse(status_code=401, content={"errors": [f"Invalid token: {str(e)}"], "data": None, "meta": None})
        except Exception as e:
            logging.error(f"Auth middleware error: {e}")
            return JSONResponse(status_code=500, content={"errors": [f"Internal Server Error: {str(e)}"], "data": None, "meta": None})
            
        return await call_next(request)

from uuid import UUID

def get_current_user(request: Request) -> UUID:
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return UUID(user_id)
