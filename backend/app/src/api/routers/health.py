from fastapi import APIRouter

router = APIRouter(tags=["health"])


# TODO [Backend] Переделать ручку health #42
@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
