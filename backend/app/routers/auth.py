from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import LoginRequest, TokenOut, UserCreate, UserOut
from ..security import create_access_token, hash_password, login_limiter, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# Valid hash used to keep login timing similar for unknown emails
_DUMMY_HASH = hash_password("dummy-password-1")


def _token_for(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


def _authenticate(db: Session, email: str, password: str, request: Request) -> User:
    key = f"{email.lower()}|{request.client.host if request.client else '?'}"
    if login_limiter.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Too many failed login attempts. Try again in 15 minutes.")
    user = db.scalar(select(User).where(User.email == email.lower()))
    ok = verify_password(password, user.hashed_password if user else _DUMMY_HASH)
    if not user or not ok:
        login_limiter.fail(key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.",
                            headers={"WWW-Authenticate": "Bearer"})
    login_limiter.reset(key)
    return user


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(body: UserCreate, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    user = User(email=email, full_name=body.full_name, hashed_password=hash_password(body.password))
    db.add(user)
    db.commit()
    return _token_for(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    return _token_for(_authenticate(db, body.email, body.password, request))


@router.post("/token", response_model=TokenOut, include_in_schema=True,
             summary="OAuth2 form login (used by the Swagger 'Authorize' button)")
def token(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return _token_for(_authenticate(db, form.username, form.password, request))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
