from app.schemas.base import ApiModel


class LoginRequest(ApiModel):
    # Accepts either a username or an email address.
    username: str
    password: str


class LoginResponse(ApiModel):
    access_token: str
    token_type: str
    username: str
    role: str


class UserResponse(ApiModel):
    id: int
    username: str
    email: str | None = None
    role: str
    is_active: bool


class RegisterRequest(ApiModel):
    email: str
    username: str


class ChangePasswordRequest(ApiModel):
    current_password: str
    new_password: str


class ForgotPasswordRequest(ApiModel):
    email: str
