<?php
namespace Example;
enum ExampleStrings: string {
    case EXAMPLE_VALUE = 'example';
    public const EXAMPLE_CONSTANT = 'example';
}
enum ExampleIntegers: int {
    case EXAMPLE_VALUE = 5;
}
enum ExampleUnits {
    case EXAMPLE_VALUE;
}
class ExampleOrdinary {
    public static int $EXAMPLE_INT = 5;
    public static string $EXAMPLE_STRING = 'example';
}
