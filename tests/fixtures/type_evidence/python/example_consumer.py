from collections.abc import Callable
from example_provider import ExampleItem as ExampleAlias


class ExampleResult:
    pass


def example_shadow[ExampleAlias](example_value: ExampleAlias) -> ExampleAlias:
    return example_value


def example_types(
    example_ordered: Callable[[ExampleAlias, ExampleResult], ExampleAlias],
    example_empty: Callable[[], ExampleResult],
    example_unspecified: Callable[..., ExampleResult],
    example_pairs: tuple[ExampleAlias, ExampleAlias],
) -> dict[ExampleAlias, list[ExampleResult]]:
    return {}


def example_explicit(example_input: None, example_callback: Callable[[None], None]) -> None:
    pass


def example_quoted(example_callback: "Callable[..., None]") -> "None":
    pass


def example_limited(example_callback: Callable[[example_type()], None]) -> None:
    pass


def example_missing():
    return None


def example_named() -> NoneType:
    raise NotImplementedError


def example_union() -> ExampleResult | None:
    return None
