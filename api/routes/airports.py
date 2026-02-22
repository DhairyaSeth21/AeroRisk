from fastapi import APIRouter
from api import pipeline

router = APIRouter()

@router.get("/airports")
def list_airports():
    return {"airports": pipeline.airports}
