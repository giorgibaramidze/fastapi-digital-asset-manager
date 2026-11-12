from typing import Annotated

from fastapi import Depends

from app.core.security import oauth2_scheme

TokenDep = Annotated[str, Depends(oauth2_scheme)]
