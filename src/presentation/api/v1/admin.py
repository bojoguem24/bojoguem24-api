from typing import Annotated

from fastapi import APIRouter, Depends

from src.application.dto.subsidy_dto import SyncResponse
from src.application.use_cases.sync_subsidies import SyncSubsidiesUseCase
from src.presentation.dependencies import get_sync_use_case, verify_admin_key

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(verify_admin_key)])


@router.post("/sync", response_model=SyncResponse, summary="수동 데이터 동기화")
async def trigger_sync(
    use_case: Annotated[SyncSubsidiesUseCase, Depends(get_sync_use_case)],
) -> SyncResponse:
    return await use_case.execute()
