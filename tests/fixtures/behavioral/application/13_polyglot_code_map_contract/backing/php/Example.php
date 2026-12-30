<?php
enum ExampleValues: int {
    case EXAMPLE_STRING = 1;
}
enum ExampleIntegers: int {
    case EXAMPLE_INTEGER = 1;
}
enum ExampleUnits {
    case EXAMPLE_VALUE;
}
class ExampleOrdinary {
    public ?string $example_value = null;
}
