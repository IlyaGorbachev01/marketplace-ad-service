class AdAlreadyArchivedError(Exception):
    """Попытка изменить уже архивированное объявление."""


class AdArchivedError(Exception):
    """Результат модерации для архивированного объявления неприменим."""


class AdNotActiveError(Exception):
    """Действие доступно только для активного объявления."""


class StaleModerationResultError(Exception):
    """Результат модерации относится к другой версии содержимого."""


class InvalidAdError(ValueError):
    """Нарушение инварианта объявления (невалидные поля)."""
