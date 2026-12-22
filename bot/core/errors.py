"""Ngoại lệ nghiệp vụ. GameError mang thông điệp hiển thị cho người chơi."""


class GameError(Exception):
    """Lỗi nghiệp vụ hiển thị cho người chơi (không phải bug)."""

    def __init__(self, message: str, *, hint: str | None = None):
        super().__init__(message)
        self.message = message
        self.hint = hint


class NotRegistered(GameError):
    def __init__(self):
        super().__init__("Đạo hữu chưa nhập đạo.", hint="Dùng `?nhapdao` hoặc `/nhapdao` để bắt đầu.")


class InsufficientResources(GameError):
    pass


class AlreadyClaimed(GameError):
    pass


class OnCooldown(GameError):
    def __init__(self, seconds: float, what: str = "Thao tác"):
        super().__init__(f"{what} đang hồi, chờ thêm {int(seconds) + 1} giây.")
        self.seconds = seconds


class Busy(GameError):
    def __init__(self):
        super().__init__("Thao tác trước của đạo hữu đang được xử lý, vui lòng chờ.")


class PermissionDenied(GameError):
    pass
