enum ExampleValues {
    EXAMPLE_ZERO,
    EXAMPLE_ONE,
    EXAMPLE_STRING = 'example',
    EXAMPLE_UNSUPPORTED = Number('1'),
    EXAMPLE_RESET = 4,
    EXAMPLE_NEXT,
}
class ExampleOrdinary {
    example_value: string | null = null;
}
function example_empty(): [] { throw 0; }
function example_fixed(): [number, string] { throw 0; }
function example_repeated(): [...number[]] { throw 0; }
function example_nested(): [[...string[]], [number, string]] { throw 0; }
function example_unsupported(): [number, typeof exampleMissing] { throw 0; }
