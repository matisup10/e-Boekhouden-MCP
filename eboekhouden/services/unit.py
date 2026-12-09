"""Unit service for the e-Boekhouden SDK."""

from collections.abc import Generator

from eboekhouden.filters import Filter
from eboekhouden.models.unit import Unit, UnitList
from eboekhouden.services.base import BaseService


class UnitService(BaseService):
    """Service for unit endpoints."""

    def list(
        self,
        *,
        limit: int | None = None,
        offset: int | None = None,
        singular: str | Filter | None = None,
        plural: str | Filter | None = None,
    ) -> UnitList:
        """Get all units.

        Args:
            limit: Number of items to retrieve (max 2000)
            offset: Number of items to skip
            singular: Filter by singular name
            plural: Filter by plural name

        Returns:
            Paginated list of units
        """
        params = self._build_params(
            limit=limit, offset=offset, singular=singular, plural=plural
        )
        response = self._get("/v1/unit", params)
        return UnitList.model_validate(response.json())

    def iter_all(self, limit: int = 100, **kwargs) -> Generator[Unit, None, None]:
        """Iterate through all units.

        Args:
            limit: Items per page
            **kwargs: Filter parameters

        Yields:
            Individual units
        """
        return self._paginate(
            "/v1/unit",
            UnitList,
            Unit,
            limit=limit,
            **kwargs,
        )
