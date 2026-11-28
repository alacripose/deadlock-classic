class Refusal(Exception):
    def __init__(self, code, message, **detail):
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail

    def as_dict(self):
        return {"code": self.code, "message": self.message, "detail": self.detail}
