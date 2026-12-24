from __future__ import annotations


class DomainError(Exception):
    """База для ошибок usecases. Маппинг в HTTP-статусы делает слой app/api (шаг 6)."""


class EventNotFound(DomainError):
    """Ресурс не найден. -> 404."""


class ValidationError(DomainError):
    """Значения корректны по формату, но невалидны семантически. -> 422."""


class EventUnexpectedStatus(DomainError):
    """Событие не подходит к действию (не published, дедлайн прошёл). -> 409."""


class TicketNotFound(DomainError):
    """Билет не найден. -> 404."""


class ProviderCommunicationError(DomainError):
    """Провайдер недоступен или отдал невалидный ответ. -> 502."""


class ProviderUnavailableError(DomainError):
    """Провайдер не отвечает (таймаут, сеть, 5xx). -> 503."""
