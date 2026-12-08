import re


class ImportIdentityNormalizer:
    def __init__(self) -> None:
        self.pattern: re.Pattern[str] = re.compile("[^a-z0-9/]")
        self.normalized: dict[str, str] = {}

    def normalize(self, value: str) -> str:
        if value not in self.normalized:
            self.normalized[value] = self.pattern.sub("", value.replace("\\", "/").strip("/").casefold())
        return self.normalized[value]
