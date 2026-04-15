class StackSageError(Exception):
    """Base exception for all Stack Sage domain errors."""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ── Auth ──────────────────────────────────────────────────────────────────────
class AuthenticationError(StackSageError):
    def __init__(self, message: str = "Could not validate credentials"):
        super().__init__(message, status_code=401)


class PermissionDeniedError(StackSageError):
    def __init__(self, message: str = "Permission denied"):
        super().__init__(message, status_code=403)


# ── Resources ─────────────────────────────────────────────────────────────────
class NotFoundError(StackSageError):
    def __init__(self, resource: str, identifier: str):
        super().__init__(f"{resource} not found: {identifier}", status_code=404)


class UserNotFoundError(NotFoundError):
    def __init__(self, identifier: str):
        super().__init__("User", identifier)


class ConversationNotFoundError(NotFoundError):
    def __init__(self, identifier: str):
        super().__init__("Conversation", identifier)


class DeckNotFoundError(NotFoundError):
    def __init__(self, identifier: str):
        super().__init__("Deck", identifier)


class CardNotFoundError(NotFoundError):
    def __init__(self, identifier: str):
        super().__init__("Card", identifier)


# ── Graph / Agent ─────────────────────────────────────────────────────────────
class AgentRoutingError(StackSageError):
    def __init__(self, message: str):
        super().__init__(f"Agent routing failed: {message}", status_code=500)


class ProfileNotFoundError(StackSageError):
    def __init__(self, user_id: str):
        super().__init__(f"Profile not found for user: {user_id}", status_code=404)


class ClarificationRequiredError(StackSageError):
    """Raised when the clarification gate determines the message is too ambiguous."""

    def __init__(self, question: str):
        super().__init__(question, status_code=200)
        self.question = question


# ── External services ─────────────────────────────────────────────────────────
class ScryfallError(StackSageError):
    def __init__(self, message: str):
        super().__init__(f"Scryfall API error: {message}", status_code=502)


class EmbeddingError(StackSageError):
    def __init__(self, message: str):
        super().__init__(f"Embedding generation failed: {message}", status_code=502)
