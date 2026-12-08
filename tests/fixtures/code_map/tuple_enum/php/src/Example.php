<?php
enum ExampleValues: string {
    case EXAMPLE_STRING = 'example';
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
