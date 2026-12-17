class EventsProviderError(Exception):
    """Базовая ошибка взаимодействия с провайдером событий."""


class EventsProviderAuthError(EventsProviderError):
    """Ошибка авторизации (HTTP 401/403). Ретраи не выполняются."""


class EventsProviderNotFound(EventsProviderError):
    """Объект не найден (HTTP 404). Ретраи не выполняются."""
